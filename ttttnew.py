import os
import sys
import re
import ctypes
from ctypes import wintypes
import struct
import shutil
import time
import platform
import subprocess
from pathlib import Path

# PyQt6 imports
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLineEdit, QLabel, QTextEdit, QFileDialog, QMessageBox,
    QComboBox, QFrame, QSizePolicy, QSpacerItem
)
from PyQt6.QtCore import Qt, QSize, QThread, pyqtSignal
from PyQt6.QtGui import QIcon

# 添加ANSI颜色支持
if os.name == "nt":
    os.system("color")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[96m"
RESET = "\033[0m"

BOLD = "\033[1m"
NO_BOLD = "\033[22m"
REVERSE = "\033[7m"
NO_REVERSE = "\033[27m"

APP_VERSION = "4.0.0"

# 工具函数
def path(path_str: str | Path):
    return Path(path_str).resolve()

def wxbasepath():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Tencent\Weixin") as key:
            return path(winreg.QueryValueEx(key, "InstallPath")[0])
    except FileNotFoundError:
        print(f"{RED}[ERR] WX 4.0 reg not found, can't auto-detect path{RESET}")
        return None

def dllpath(dllpath_str: str):
    if not dllpath_str:
        base = wxbasepath()
        if base:
            for version in base.iterdir():
                if version.is_dir() and version.name.startswith("4."):
                    dll_file = version / "Weixin.dll"
                    if dll_file.exists():
                        print(f"{GREEN}[auto]{RESET} {dll_file}")
                        return dll_file
            print(f"{RED}[ERR] Weixin.dll not found in '{base}'{RESET}")
        return None
    dllpath_str = dllpath_str.strip('"').strip("'")
    return path(dllpath_str)

def search_wav_patterns(data: bytes, pattern: str | bytes) -> list[int]:
    if isinstance(pattern, str):
        pattern = pattern.encode()
    assert isinstance(pattern, bytes)
    pattern = b"".join(
        b"." if bytes([c]) == b"?" else re.escape(bytes([c])) for c in pattern
    )
    print(f"> {pattern.decode('utf-8', 'ignore')}")
    
    regex = re.compile(pattern, re.DOTALL)
    matches = [m.start() for m in regex.finditer(data)]
    
    if not matches:
        print(f"{YELLOW}[WARN] Pattern <{pattern.decode('utf-8', 'ignore')}> not found{RESET}")
        return []
    print(f"{GREEN}[√] Found {len(matches)} pattern{'' if len(matches) == 1 else 's'}{RESET}")
    return matches

def extract_wav_files(dll_path: str, output_dir: str = ".") -> list[dict]:
    """从DLL中提取WAV文件"""
    try:
        with open(dll_path, "rb") as f:
            data = f.read()
    except Exception as e:
        print(f"{RED}[ERR] Failed to read DLL: {e}{RESET}")
        return []
    
    WAV_PATTERN = "RIFF????WAVEfmt"
    print(f"\n> Find WAV header")
    matches = search_wav_patterns(data, WAV_PATTERN)
    
    extracted_files = []
    print(f"\n> Export files")
    for i, idx in enumerate(matches):
        length_offset = idx - 4
        length_data = data[length_offset : length_offset + 4]
        wav_length = int.from_bytes(length_data, "big")
        
        if wav_length > len(data):
            print(f"{YELLOW}[WARN] Invalid WAV length: {wav_length:X}{RESET}")
            continue
            
        wav_data = data[idx : idx + wav_length]
        outpath = os.path.join(output_dir, f"Sound_{i}_{wav_length:08X}.wav")
        
        try:
            with open(outpath, "wb") as f:
                f.write(wav_data)
                print(f"{GREEN}[√] Sound file at Weixin.dll[{idx:08X}:{idx + wav_length:08X}] -> {outpath}{RESET}")
                extracted_files.append({
                    "index": i,
                    "offset": idx,
                    "length": wav_length,
                    "path": outpath,
                    "data": wav_data
                })
        except PermissionError:
            print(f"{RED}[ERR] The file '{outpath}' is in use, please close it and try again{RESET}")
        except Exception as e:
            print(f"{RED}[ERR] Failed to save {outpath}: {e}{RESET}")
    
    return extracted_files


class WeChat4ReplaceWorker(QThread):
    finished = pyqtSignal(bool, str)
    log = pyqtSignal(str, str)  # level, message

    def __init__(self, dll_path: str, sound_entry: dict, new_wav_path: str):
        super().__init__()
        self.dll_path = dll_path
        self.sound_entry = sound_entry
        self.new_wav_path = new_wav_path

    def _log(self, level: str, message: str):
        self.log.emit(level, message)

    def run(self):
        try:
            self._log("info", f"Loading DLL bytes: {self.dll_path}")
            with open(self.dll_path, "rb") as f:
                data = bytearray(f.read())

            idx = self.sound_entry["data_offset"]
            length_offset = idx - 4
            wav_length = int.from_bytes(data[length_offset:length_offset + 4], "big")

            if not os.path.exists(self.new_wav_path):
                self._log("error", f"WAV not found: {self.new_wav_path}")
                self.finished.emit(False, "新WAV文件不存在")
                return

            with open(self.new_wav_path, "rb") as wf:
                wav_data = wf.read()

            if not (len(wav_data) >= 16 and wav_data[:4] == b"RIFF" and wav_data[8:15] == b"WAVEfmt"):
                self._log("error", f"Invalid WAV header: {wav_data[:16] if len(wav_data) >= 16 else wav_data}")
                self.finished.emit(False, "无效的WAV文件头，请使用标准WAV文件")
                return

            # Enforce 44100Hz like BetterWX script
            rate = int.from_bytes(wav_data[0x18:0x1C], "little") if len(wav_data) >= 0x1C else 0
            if rate != 44100:
                self._log("warning", f"Sample rate is {rate}Hz, expected 44100Hz")

            # Ensure data chunk starts at 0x24, adjust RIFF size, and strip metadata if needed
            if wav_data[0x24:0x28] != b"data":
                data_pos = wav_data.find(b"data", 0x24)
                if data_pos == -1 or data_pos + 8 > len(wav_data):
                    self._log("error", "WAV data chunk not found")
                    self.finished.emit(False, "未找到WAV数据块(data)")
                    return
                skipped = wav_data[0x24:data_pos]
                riff_size = len(wav_data) - 8 - len(skipped)
                wav_data = (
                    wav_data[:0x04]
                    + riff_size.to_bytes(4, "little")
                    + wav_data[0x08:0x24]
                    + wav_data[data_pos:]
                )
                if skipped:
                    preview = skipped[:40].decode("ascii", "replace") + ("..." if len(skipped) > 40 else "")
                    self._log("warning", f"Skipped {len(skipped)} bytes of metadata: {preview}")

            # Fit into reserved length (truncate or pad with zeros)
            if len(wav_data) > wav_length:
                self._log("warning", f"Sound too long ({len(wav_data):X} > {wav_length:X}), truncating")
                wav_data = wav_data[:wav_length]
            elif len(wav_data) < wav_length:
                pad = wav_length - len(wav_data)
                self._log("info", f"Sound too short, padding {pad} zero bytes")
                wav_data += b"\x00" * pad

            # Backup before writing
            backup_path = self.dll_path + ".bak"
            if not os.path.exists(backup_path):
                try:
                    shutil.copy2(self.dll_path, backup_path)
                    self._log("success", f"Backup created: {backup_path}")
                except PermissionError:
                    self._log("error", "Backup failed, need administrator permission")
                    self.finished.emit(False, "创建备份失败，请以管理员身份运行")
                    return

            # Write patch
            data[idx:idx + wav_length] = wav_data
            try:
                with open(self.dll_path, "wb") as f:
                    f.write(data)
                self._log("success", "DLL saved successfully")
                self.finished.emit(True, "替换成功！请重启微信")
            except PermissionError:
                self._log("error", "Write failed, file might be in use")
                self.finished.emit(False, "写入失败，文件可能被占用或权限不足")

        except Exception as e:
            self._log("error", f"Unexpected error: {e}")
            self.finished.emit(False, f"发生错误: {e}")


class WeChat4Editor(QMainWindow):
    log_signal = pyqtSignal(str, str)  # level, message

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"微信4.0 提示音修改 {APP_VERSION}")
        if os.path.exists("logo.png"):
            self.setWindowIcon(QIcon("logo.png"))

        self.dll_path: str = ""
        self.new_wav_path: str = ""
        self.found_sounds: list[dict] = []  # {index, length, name, data_offset}
        self.export_dir: str = ""

        self._build_ui()
        self._connect()
        self._auto_detect_weixin_dll()

    def _build_ui(self):
        central = QWidget()
        layout = QVBoxLayout(central)

        # DLL selector
        dll_row = QHBoxLayout()
        dll_row.addWidget(QLabel("Weixin.dll 路径:"))
        self.dll_edit = QLineEdit()
        self.dll_edit.setPlaceholderText("选择或自动检测 Weixin.dll")
        dll_row.addWidget(self.dll_edit, 1)
        self.dll_browse_btn = QPushButton("浏览")
        dll_row.addWidget(self.dll_browse_btn)
        self.dll_auto_btn = QPushButton("检测")
        dll_row.addWidget(self.dll_auto_btn)
        layout.addLayout(dll_row)

        # Found sounds
        sound_row = QHBoxLayout()
        sound_row.addWidget(QLabel("目标声音:"))
        self.sound_combo = QComboBox()
        sound_row.addWidget(self.sound_combo, 1)
        layout.addLayout(sound_row)

        # WAV selector
        wav_row = QHBoxLayout()
        wav_row.addWidget(QLabel("新的 .wav:"))
        self.wav_edit = QLineEdit()
        self.wav_edit.setPlaceholderText("选择新的提示音 .wav (44100Hz)")
        wav_row.addWidget(self.wav_edit, 1)
        self.wav_browse_btn = QPushButton("浏览")
        wav_row.addWidget(self.wav_browse_btn)
        layout.addLayout(wav_row)

        # Export row
        export_row = QHBoxLayout()
        export_row.addWidget(QLabel("导出目录:"))
        self.export_dir_edit = QLineEdit()
        self.export_dir_edit.setPlaceholderText("选择导出目录，留空则每次导出时选择")
        export_row.addWidget(self.export_dir_edit, 1)
        self.export_browse_btn = QPushButton("选择目录")
        export_row.addWidget(self.export_browse_btn)
        self.export_selected_btn = QPushButton("导出所选")
        export_row.addWidget(self.export_selected_btn)
        self.export_all_btn = QPushButton("导出全部")
        export_row.addWidget(self.export_all_btn)
        layout.addLayout(export_row)

        # Actions
        action_row = QHBoxLayout()
        self.replace_btn = QPushButton("执行替换")
        action_row.addWidget(self.replace_btn)
        action_row.addSpacerItem(QSpacerItem(20, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))
        layout.addLayout(action_row)

        # Log
        layout.addWidget(QLabel("日志:"))
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setFixedHeight(160)
        layout.addWidget(self.log_edit)

        self.setCentralWidget(central)
        self.statusBar().showMessage("就绪")
        self._update_actions()

    def _connect(self):
        self.log_signal.connect(self._append_log)
        self.dll_browse_btn.clicked.connect(self._browse_dll)
        self.dll_auto_btn.clicked.connect(self._auto_detect_weixin_dll)
        self.wav_browse_btn.clicked.connect(self._browse_wav)
        self.export_browse_btn.clicked.connect(self._browse_export_dir)
        self.export_selected_btn.clicked.connect(self._on_export_selected)
        self.export_all_btn.clicked.connect(self._on_export_all)
        self.dll_edit.textChanged.connect(self._on_dll_changed)
        self.wav_edit.textChanged.connect(self._on_wav_changed)
        self.replace_btn.clicked.connect(self._on_replace_clicked)

    def _append_log(self, level: str, message: str):
        timestamp = time.strftime("%H:%M:%S")
        self.log_edit.append(f"[{timestamp}] [{level.upper()}] {message}")

    def _update_actions(self):
        has_dll = bool(self.dll_path and os.path.exists(self.dll_path))
        has_wav = bool(self.new_wav_path and os.path.exists(self.new_wav_path) and self.new_wav_path.lower().endswith('.wav'))
        has_sound = self.sound_combo.count() > 0 and self.sound_combo.currentIndex() >= 0
        self.replace_btn.setEnabled(has_dll and has_wav and has_sound)
        self.export_selected_btn.setEnabled(has_dll and has_sound)
        self.export_all_btn.setEnabled(has_dll and self.sound_combo.count() > 0)

    # -------- Detection & Scan --------
    def _auto_detect_weixin_dll(self):
        path = self._resolve_weixin_dll_via_registry()
        if path and os.path.exists(path):
            self.dll_edit.setText(path)
            self.log_signal.emit("success", f"自动检测到 Weixin.dll: {path}")
        else:
            # Try common paths
            candidates = self._search_common_paths_for_weixin()
            for p in candidates:
                if os.path.exists(p):
                    self.dll_edit.setText(p)
                    self.log_signal.emit("success", f"自动检测到 Weixin.dll: {p}")
                    return
            self.log_signal.emit("warning", "未能自动检测到 Weixin.dll，请手动选择")

    def _resolve_weixin_dll_via_registry(self) -> str | None:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Tencent\Weixin") as key:
                install_path = Path(winreg.QueryValueEx(key, "InstallPath")[0])
                # Find version folders starting with 4.
                if install_path.exists():
                    for sub in sorted(install_path.iterdir(), reverse=True):
                        if sub.is_dir() and sub.name.startswith("4."):
                            wxdll = sub / "Weixin.dll"
                            if wxdll.exists():
                                return str(wxdll)
                # Fallback single file
                wxdll = install_path / "Weixin.dll"
                if wxdll.exists():
                    return str(wxdll)
        except Exception:
            pass
        return None

    def _search_common_paths_for_weixin(self) -> list[str]:
        homes = [os.environ.get("ProgramFiles(x86)", r"C:\\Program Files (x86)"),
                 os.environ.get("ProgramFiles", r"C:\\Program Files"),
                 str(Path.home() / "AppData" / "Local" / "Programs" / "WeChat")]
        results: list[str] = []
        for base in homes:
            base_path = Path(base) / "Tencent" / "WeChat"
            if base_path.exists():
                # search nested version directories
                for p in base_path.rglob("Weixin.dll"):
                    results.append(str(p))
        return results

    def _on_dll_changed(self, text: str):
        self.dll_path = text.strip()
        self._scan_dll_for_sounds()
        self._update_actions()

    def _on_wav_changed(self, text: str):
        self.new_wav_path = text.strip()
        self._update_actions()

    def _browse_dll(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择 Weixin.dll", self.dll_path or str(Path.home()), "DLL 文件 (*.dll);")
        if path:
            self.dll_edit.setText(path)

    def _browse_wav(self):
        init_dir = os.path.dirname(self.new_wav_path or self.dll_path) if (self.new_wav_path or self.dll_path) else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(self, "选择新的 .wav", init_dir, "WAV 文件 (*.wav);")
        if path:
            self.wav_edit.setText(path)

    def _browse_export_dir(self):
        init_dir = self.export_dir or os.path.dirname(self.dll_path) or str(Path.home())
        path = QFileDialog.getExistingDirectory(self, "选择导出目录", init_dir)
        if path:
            self.export_dir = path
            self.export_dir_edit.setText(path)

    def _scan_dll_for_sounds(self):
        self.sound_combo.clear()
        self.found_sounds = []
        path = self.dll_path
        if not path or not os.path.exists(path):
            return
        try:
            with open(path, "rb") as f:
                data = f.read()
        except Exception as e:
            self.log_signal.emit("error", f"读取DLL失败: {e}")
            return

        pattern = re.compile(b"RIFF....WAVEfmt", re.DOTALL)
        matches = [m.start() for m in pattern.finditer(data)]
        if not matches:
            self.log_signal.emit("warning", "未在DLL中找到内置WAV")
            return

        names_map = {
            (0, 0x000110D0): "Lock",
            (1, 0x0001678C): "Notify",
            (2, 0x00022E2C): "Call Action",
            (3, 0x000857AE): "Call Ring",
            (4, 0x000126E0): "Unlock",
        }

        for i, idx in enumerate(matches):
            if idx < 4:
                continue
            length_bytes = data[idx - 4: idx]
            if len(length_bytes) != 4:
                continue
            length = int.from_bytes(length_bytes, "big")
            name = names_map.get((i, length), f"Sound {i}")
            entry = {
                "index": i,
                "length": length,
                "name": name,
                "data_offset": idx,
            }
            self.found_sounds.append(entry)
            display = f"{i}: {name} (len=0x{length:08X})"
            self.sound_combo.addItem(display, entry)

        self.log_signal.emit("success", f"扫描到 {len(self.found_sounds)} 个声音")
        # Prefer Notify if exists
        for j in range(self.sound_combo.count()):
            entry = self.sound_combo.itemData(j)
            if entry and entry.get("name") == "Notify":
                self.sound_combo.setCurrentIndex(j)
                break

    # -------- Export flow --------
    def _ensure_export_dir(self) -> str | None:
        out = (self.export_dir_edit.text().strip() or self.export_dir).strip()
        if not out:
            # ask user
            init_dir = os.path.dirname(self.dll_path) or str(Path.home())
            chosen = QFileDialog.getExistingDirectory(self, "选择导出目录", init_dir)
            if not chosen:
                return None
            out = chosen
            self.export_dir = out
            self.export_dir_edit.setText(out)
        try:
            os.makedirs(out, exist_ok=True)
        except Exception as e:
            QMessageBox.critical(self, "创建目录失败", f"无法创建目录:\n{out}\n错误: {e}")
            return None
        return out

    def _on_export_selected(self):
        if self.sound_combo.count() == 0:
            QMessageBox.warning(self, "未找到声音", "未扫描到任何内置WAV，无法导出。")
            return
        if not (self.dll_path and os.path.exists(self.dll_path)):
            QMessageBox.warning(self, "无效DLL", "请先选择有效的 Weixin.dll")
            return
        entry = self.sound_combo.currentData()
        if not entry:
            QMessageBox.warning(self, "无效选择", "请先选择要导出的声音。")
            return
        outdir = self._ensure_export_dir()
        if not outdir:
            return
        try:
            with open(self.dll_path, "rb") as f:
                data = f.read()
            idx = entry["data_offset"]
            length = entry["length"]
            wav_data = data[idx: idx + length]
            outname = f"Sound_{entry['index']}_{length:08X}.wav"
            outpath = os.path.join(outdir, outname)
            with open(outpath, "wb") as wf:
                wf.write(wav_data)
            self.log_signal.emit("success", f"导出成功: {outpath}")
            QMessageBox.information(self, "导出完成", f"文件已导出:\n{outpath}")
        except Exception as e:
            self.log_signal.emit("error", f"导出失败: {e}")
            QMessageBox.critical(self, "导出失败", f"导出失败:\n{e}")

    def _on_export_all(self):
        if not (self.dll_path and os.path.exists(self.dll_path)):
            QMessageBox.warning(self, "无效DLL", "请先选择有效的 Weixin.dll")
            return
        outdir = self._ensure_export_dir()
        if not outdir:
            return
        try:
            with open(self.dll_path, "rb") as f:
                data = f.read()
            pattern = re.compile(b"RIFF....WAVEfmt", re.DOTALL)
            matches = [m.start() for m in pattern.finditer(data)]
            if not matches:
                QMessageBox.information(self, "未找到", "未在DLL中找到内置WAV")
                return
            count = 0
            for i, idx in enumerate(matches):
                if idx < 4:
                    continue
                length_bytes = data[idx - 4: idx]
                if len(length_bytes) != 4:
                    continue
                wav_length = int.from_bytes(length_bytes, "big")
                if wav_length <= 0 or wav_length > len(data):
                    continue
                wav_data = data[idx: idx + wav_length]
                outname = f"Sound_{i}_{wav_length:08X}.wav"
                outpath = os.path.join(outdir, outname)
                try:
                    with open(outpath, "wb") as wf:
                        wf.write(wav_data)
                    count += 1
                    self.log_signal.emit("success", f"导出 {outname}")
                except Exception as e:
                    self.log_signal.emit("error", f"保存失败 {outname}: {e}")
            QMessageBox.information(self, "导出完成", f"已导出 {count} 个文件到:\n{outdir}")
        except Exception as e:
            self.log_signal.emit("error", f"批量导出失败: {e}")
            QMessageBox.critical(self, "导出失败", f"批量导出失败:\n{e}")

    # -------- Replace flow --------
    def _on_replace_clicked(self):
        if self._wechat_running():
            QMessageBox.critical(self, "操作被阻止", "检测到微信/Weixin正在运行！\n请先完全关闭后再执行替换。")
            return
        if self.sound_combo.count() == 0:
            QMessageBox.warning(self, "未找到声音", "未扫描到任何内置WAV，无法替换。")
            return
        entry = self.sound_combo.currentData()
        if not entry:
            QMessageBox.warning(self, "无效选择", "请先选择要替换的声音。")
            return

        self.replace_btn.setEnabled(False)
        self.statusBar().showMessage("正在替换...")
        worker = WeChat4ReplaceWorker(self.dll_path, entry, self.new_wav_path)
        worker.log.connect(self.log_signal.emit)
        worker.finished.connect(self._on_replace_finished)
        self._worker = worker
        worker.start()

    def _on_replace_finished(self, success: bool, message: str):
        self.replace_btn.setEnabled(True)
        self.statusBar().showMessage("就绪", 3000)
        if success:
            self.log_signal.emit("success", message)
            QMessageBox.information(self, "成功", message)
        else:
            self.log_signal.emit("error", message)
            QMessageBox.critical(self, "失败", message)

    def _wechat_running(self) -> bool:
        try:
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE
            proc = subprocess.Popen(['tasklist', '/FI', 'IMAGENAME eq Weixin.exe'],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, startupinfo=startupinfo)
            out_wx, _ = proc.communicate(timeout=5)
            if 'Weixin.exe' in out_wx:
                return True
            # Also check legacy name just in case
            proc2 = subprocess.Popen(['tasklist', '/FI', 'IMAGENAME eq WeChat.exe'],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, startupinfo=startupinfo)
            out_wc, _ = proc2.communicate(timeout=5)
            return 'WeChat.exe' in out_wc
        except Exception:
            # If detection fails, be conservative and block to prevent corruption
            return True


def ensure_admin() -> bool:
    if platform.system() != "Windows":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin_if_needed():
    if platform.system() != "Windows":
        return
    if ensure_admin():
        return
    try:
        params = subprocess.list2cmdline(sys.argv)
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
        if ret > 32:
            sys.exit(0)
        else:
            app = QApplication.instance() or QApplication(sys.argv)
            QMessageBox.critical(None, "权限错误", f"无法获取管理员权限 (错误码: {ret})。请手动以管理员身份运行本程序。")
            sys.exit(1)
    except Exception as e:
        app = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.critical(None, "错误", f"尝试提升权限时出错: {e}\n请手动以管理员身份运行。")
        sys.exit(1)


def main():
    if platform.system() == "Windows":
        relaunch_as_admin_if_needed()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("WeChat4SoundChanger")
    app.setApplicationVersion(APP_VERSION)

    win = WeChat4Editor()
    win.resize(QSize(760, 420))
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()


