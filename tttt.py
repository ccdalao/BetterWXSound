import os
import sys
import array
import ctypes
from ctypes import wintypes
import hashlib
import shutil
import threading
import configparser
from pathlib import Path
import time
import platform
import subprocess
import requests
import webbrowser
import re
import wave
import struct
import json

# =============================================================================
# =============================================================================
# =============================================================================
# 程序功能总览
# -----------------------------------------------------------------------------
# 本文件实现一个 PyQt6 桌面工具，用于修改微信提示音：
# 1. 读取微信资源文件中的音频提示音资源。
# 2. 将用户选择的新音频写回微信资源，并在写入前创建备份。
# 3. 扫描新版微信资源文件中内嵌的提示音并支持替换。
# 4. 提供在线铃声列表、试听、下载应用、点赞记录等界面功能。
# 5. 启动时检查管理员权限和远端版本更新。
#
# 说明：本次整理仅添加注释和功能区域分隔，不改变任何执行逻辑。
# =============================================================================
# =============================================================================
# =============================================================================

# =============================================================================
# =============================================================================
# =============================================================================
# 依赖导入区域
# -----------------------------------------------------------------------------
# 标准库负责文件、系统权限、系统接口、进程、音频头和配置处理；
# 网络请求和浏览器模块负责访问在线铃声和更新接口；
# 界面库负责桌面窗口、控件、线程信号和图标等图形界面能力。
# =============================================================================
# =============================================================================
# =============================================================================

# 图形界面库导入
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLineEdit, QLabel, QTextEdit, QFileDialog, QMessageBox,
    QStyleFactory, QStatusBar, QSizePolicy, QFrame, QTabWidget,
    QListWidget, QListWidgetItem, QScrollArea, QGridLayout, QComboBox, QSpacerItem, QProgressBar, QTabBar,
    QStackedWidget, QButtonGroup
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QPropertyAnimation, QEasingCurve, QRect, QPoint, QTimer
from PyQt6.QtGui import QFont, QPalette, QColor, QIcon, QMouseEvent, QPixmap # 用于显示程序图标和界面Logo

try:
    from qfluentwidgets import (
        setTheme,
        Theme,
        PushButton as FluentPushButton,
        PrimaryPushButton as FluentPrimaryPushButton,
        LineEdit as FluentLineEdit,
        ComboBox as FluentComboBox,
        CardWidget,
        BodyLabel,
        SubtitleLabel,
    )
    QFLUENT_AVAILABLE = True
except Exception:
    QFLUENT_AVAILABLE = False
    setTheme = None
    Theme = None
    FluentPushButton = QPushButton
    FluentPrimaryPushButton = QPushButton
    FluentLineEdit = QLineEdit
    FluentComboBox = QComboBox
    CardWidget = QFrame
    BodyLabel = QLabel
    SubtitleLabel = QLabel

# =============================================================================
# =============================================================================
# =============================================================================
# 经常修改的固定变量区域
# -----------------------------------------------------------------------------
# 这里集中放置配置文件、版本号、远端接口等常见维护项。
# 调整版本号、配置键名或服务器接口地址时，优先修改本区域。
# =============================================================================
# =============================================================================
# =============================================================================

CONFIG_FILE = "config.ini"
FIRST_RUN_SECTION = "TutorialPyQt"
FIRST_RUN_KEY = "first_run_completed_pyqt"
LIKED_RINGTONES_SECTION = "LikedRingtones"
APP_VERSION = "1.0.4"

ONLINE_RINGTONES_LIST_API_URL = "http://blog.ercer.cn/WTT/api/list_ringtones.php"
ONLINE_RINGTONE_LIKE_API_URL = "http://blog.ercer.cn/WTT/api/like_ringtone.php"
UPDATE_CHECK_API_URL = "http://blog.ercer.cn/WTT/api/check_update.php"

WEIXIN_SOUND_TARGETS = {
    "notify": {
        "index": 1,
        "length": 0x0001678C,
        "known_length": 0x0001678C,
        "name": "Notify",
        "label": "新消息通知",
    },
    "call_ring": {
        "index": 3,
        "length": 0x000857AE,
        "known_length": 0x000857AE,
        "name": "Call Ring",
        "label": "通话来电铃声",
    },
}

WEIXIN_SOUND_INDEX_MAP = {
    info["index"]: target_key
    for target_key, info in WEIXIN_SOUND_TARGETS.items()
}

# ======================
# ====================== 打包资源路径处理 ======================
# ======================
def get_app_dir():
    """返回程序所在目录：打包后为 exe 所在目录，源码运行为脚本所在目录。

    统一用它定位 config.ini、cache、default_sounds、temp_downloads，
    避免从其他工作目录启动时把这些文件写到别处。
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def resource_path(relative_path):
    """获取资源文件的绝对路径，兼容PyInstaller打包后的环境"""
    try:
        # 打包环境会创建临时文件夹，并将路径存储在运行时变量中。
        base_path = sys._MEIPASS
    except Exception:
        # 如果不是打包环境，使用脚本所在目录（不受启动时工作目录影响）
        base_path = get_app_dir()
    
    return os.path.join(base_path, relative_path)


# ======================
# ====================== WAV 解析与规范化区域 ======================
# ======================
# 旧版微信（4.0/4.1）解码提示音时参数是写死的：44100Hz、16 位、双声道 PCM，音频数据从 0x2C 开始，
# 采样率不对会导致播放速度异常，fmt 与 data 之间多出元数据块会被当成音频数据播放（爆音）；
# 新版微信虽然按 WAV 头解析，但写入前统一规范成标准 44 字节头的 44100Hz / 16 位 / 双声道 PCM，对新旧版本都兼容。
# fmt 块前带有 bext / JUNK / LIST 等元数据块的文件同样是合法 WAV，不能当成坏文件拒绝。
WECHAT_WAV_SAMPLE_RATE = 44100
WECHAT_WAV_CHANNELS = 2
WECHAT_WAV_BITS = 16


def parse_wav_info(wav_data):
    """解析 RIFF/WAVE 的 chunk 结构，返回格式信息字典。

    fmt 块前允许出现 bext、JUNK、LIST 等合法元数据块，不能假设 fmt 一定紧跟在 WAVE 之后。
    """
    info = {
        "ok": False,
        "error": "",
        "audio_format": 0,
        "channels": 0,
        "sample_rate": 0,
        "bits_per_sample": 0,
        "block_align": 0,
        "data_offset": None,
        "data_size": None,
        "extra_bytes": 0,
    }
    if len(wav_data) < 12 or wav_data[:4] != b"RIFF" or wav_data[8:12] != b"WAVE":
        info["error"] = "缺少 RIFF/WAVE 文件头"
        return info

    pos = 12
    fmt_found = False
    while pos + 8 <= len(wav_data):
        chunk_id = wav_data[pos:pos + 4]
        chunk_size = int.from_bytes(wav_data[pos + 4:pos + 8], "little")
        body = pos + 8
        if chunk_id == b"fmt " and chunk_size >= 16 and body + 16 <= len(wav_data):
            info["audio_format"] = int.from_bytes(wav_data[body:body + 2], "little")
            info["channels"] = int.from_bytes(wav_data[body + 2:body + 4], "little")
            info["sample_rate"] = int.from_bytes(wav_data[body + 4:body + 8], "little")
            info["block_align"] = int.from_bytes(wav_data[body + 12:body + 14], "little")
            info["bits_per_sample"] = int.from_bytes(wav_data[body + 14:body + 16], "little")
            if info["audio_format"] == 0xFFFE and chunk_size >= 40 and body + 26 <= len(wav_data):
                # WAVE_FORMAT_EXTENSIBLE：真实编码格式在 SubFormat GUID 的前两个字节
                info["audio_format"] = int.from_bytes(wav_data[body + 24:body + 26], "little")
            fmt_found = True
        elif chunk_id == b"data":
            info["data_offset"] = body
            info["data_size"] = chunk_size
            info["extra_bytes"] = max(0, pos - 36)
            break
        pos = body + chunk_size + (chunk_size & 1)

    if not fmt_found:
        info["error"] = "缺少 fmt 数据块"
        return info

    info["ok"] = True
    return info


def _wav_payload_to_pcm16(payload, audio_format, bits_per_sample):
    """把 data 块里的音频负载转换成 16 位小端 PCM 字节。"""
    if audio_format == 1:  # PCM
        if bits_per_sample == 16:
            return payload[:len(payload) // 2 * 2]
        if bits_per_sample == 8:
            out = array.array("h", ((b - 128) << 8 for b in payload))
            return out.tobytes()
        if bits_per_sample == 24:
            usable = len(payload) // 3 * 3
            out = bytearray(usable // 3 * 2)
            out[0::2] = payload[1:usable:3]
            out[1::2] = payload[2:usable:3]
            return bytes(out)
        if bits_per_sample == 32:
            usable = len(payload) // 4 * 4
            out = bytearray(usable // 4 * 2)
            out[0::2] = payload[2:usable:4]
            out[1::2] = payload[3:usable:4]
            return bytes(out)
        raise ValueError(f"不支持的 PCM 位深：{bits_per_sample} 位")
    if audio_format == 3:  # IEEE Float
        if bits_per_sample == 32:
            count = len(payload) // 4
            values = struct.unpack(f"<{count}f", payload[:count * 4])
        elif bits_per_sample == 64:
            count = len(payload) // 8
            values = struct.unpack(f"<{count}d", payload[:count * 8])
        else:
            raise ValueError(f"不支持的浮点位深：{bits_per_sample} 位")
        out = array.array("h", (
            max(-32768, min(32767, int(round(value * 32767))))
            for value in values
        ))
        return out.tobytes()
    raise ValueError(f"不支持的 WAV 编码格式（format={audio_format}），仅支持 PCM 或 IEEE Float")


def _pcm16_to_stereo(pcm16, channels):
    """把 16 位 PCM 转成双声道：单声道复制一份，多声道取前两个声道。"""
    if channels == 2:
        return pcm16
    if channels < 1:
        raise ValueError("声道数无效")
    samples = array.array("h")
    samples.frombytes(pcm16[:len(pcm16) // 2 * 2])
    frames = len(samples) // channels
    out = array.array("h", [0]) * (frames * 2)
    if channels == 1:
        out[0::2] = samples[:frames]
        out[1::2] = samples[:frames]
    else:
        out[0::2] = samples[0:frames * channels:channels]
        out[1::2] = samples[1:frames * channels:channels]
    return out.tobytes()


def _resample_pcm16(pcm16, source_rate, target_rate, channels=2):
    """把 16 位 PCM 重采样到目标采样率。优先使用标准库 audioop，缺失时退回线性插值。"""
    if source_rate == target_rate or not pcm16:
        return pcm16
    try:
        import audioop  # Python 3.13 起已从标准库移除，因此下面还有纯 Python 兜底
        converted, _state = audioop.ratecv(pcm16, 2, channels, source_rate, target_rate, None)
        return converted
    except Exception:
        pass
    samples = array.array("h")
    samples.frombytes(pcm16)
    frames = len(samples) // channels
    if frames <= 1:
        return pcm16
    out_frames = max(1, int(round(frames * target_rate / source_rate)))
    out = array.array("h", [0]) * (out_frames * channels)
    step = source_rate / target_rate
    last = frames - 1
    for i in range(out_frames):
        pos = i * step
        i0 = int(pos)
        if i0 >= last:
            for c in range(channels):
                out[i * channels + c] = samples[last * channels + c]
            continue
        frac = pos - i0
        base = i0 * channels
        nxt = base + channels
        for c in range(channels):
            a = samples[base + c]
            b = samples[nxt + c]
            out[i * channels + c] = int(round(a + (b - a) * frac))
    return out.tobytes()


def build_wechat_wav_header(data_size):
    """生成微信使用的标准 44 字节 WAV 头（44100Hz、16 位、双声道 PCM）。"""
    block_align = WECHAT_WAV_CHANNELS * (WECHAT_WAV_BITS // 8)
    return (
        b"RIFF" + struct.pack("<I", 36 + data_size) + b"WAVE"
        + b"fmt " + struct.pack(
            "<IHHIIHH", 16, 1, WECHAT_WAV_CHANNELS, WECHAT_WAV_SAMPLE_RATE,
            WECHAT_WAV_SAMPLE_RATE * block_align, block_align, WECHAT_WAV_BITS
        )
        + b"data" + struct.pack("<I", data_size)
    )


def convert_wav_to_wechat_pcm(wav_data, wav_info=None):
    """把任意合法 WAV 规范成微信要求的 44100Hz / 16 位 / 双声道 PCM 数据。

    返回 (pcm16_bytes, changes)：changes 是本次做过的转换说明列表；失败时抛出 ValueError。
    """
    if wav_info is None:
        wav_info = parse_wav_info(wav_data)
    if not wav_info.get("ok"):
        raise ValueError(wav_info.get("error") or "无效的WAV文件头")

    channels = wav_info.get("channels") or 0
    rate = wav_info.get("sample_rate") or 0
    bits = wav_info.get("bits_per_sample") or 0
    audio_format = wav_info.get("audio_format") or 0
    if channels < 1:
        raise ValueError("声道数无效")
    if rate < 1:
        raise ValueError("采样率无效")

    data_offset = wav_info.get("data_offset")
    if data_offset is None:
        raise ValueError("缺少 data 数据块")
    data_size = wav_info.get("data_size")
    if not data_size or data_size <= 0:
        data_size = len(wav_data) - data_offset
    payload = wav_data[data_offset:data_offset + data_size]
    if not payload:
        raise ValueError("WAV 中没有音频数据")

    changes = []
    if wav_info.get("extra_bytes"):
        changes.append(f"移除 {wav_info['extra_bytes']} 字节额外元数据")
    if audio_format != 1 or bits != WECHAT_WAV_BITS:
        changes.append(f"{bits} 位 format={audio_format} → 16 位 PCM")

    pcm16 = _wav_payload_to_pcm16(payload, audio_format, bits)

    if channels != WECHAT_WAV_CHANNELS:
        changes.append(f"{channels} 声道 → 双声道")
        pcm16 = _pcm16_to_stereo(pcm16, channels)

    if rate != WECHAT_WAV_SAMPLE_RATE:
        changes.append(f"{rate}Hz → {WECHAT_WAV_SAMPLE_RATE}Hz")
        pcm16 = _resample_pcm16(pcm16, rate, WECHAT_WAV_SAMPLE_RATE, WECHAT_WAV_CHANNELS)

    pcm16 = pcm16[:len(pcm16) // 4 * 4]
    return pcm16, changes

# ======================
# ====================== Windows 系统接口固定常量区域 ======================
# ======================
# 这些常量与系统资源接口调用绑定，属于固定值区域。
# 修改它们会影响资源文件查找、加载和替换行为。
# 资源类型常量
RT_WAVE = "WAVE"  # 音频资源类型标识符，用于标识声音资源
RT_RCDATA = 10    # 自定义资源类型标识符，有时音频资源也可能存储为此类型

# 资源加载标志
LOAD_LIBRARY_AS_DATAFILE = 0x0002  # 将文件加载为数据文件而非可执行文件，这样可以访问资源而不执行代码

# ======================
# ====================== 资源文件提取与替换核心逻辑 ======================
# ======================
# 该区域直接调用 Windows 系统资源接口：
# - extract_resource：从微信资源文件中尝试定位并导出提示音资源。
# - replace_resource：备份微信资源文件后将新的音频数据写回原资源位置。
# 这些函数被后台线程调用，日志通过界面信号回传到窗口。
def extract_resource(dll_path, log_emitter_signal=None):
    """
    从DLL中提取WAVE资源118（微信提示音）
    log_emitter_signal：用于向界面发送日志消息的 PyQt 信号，参数为日志级别和消息文本。
    """
    def _log(message, level="info"):
        if log_emitter_signal:
            log_emitter_signal.emit(level, message)
        else:
            print(f"[{level.upper()}] {message}") # 没有界面信号时输出到控制台

    _log(f"正在解析DLL: {dll_path}")
    
    if not os.path.exists(dll_path):
        _log(f"错误: 文件 {dll_path} 不存在", "error")
        return None
    
    try:
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        
        kernel32.LoadLibraryExW.argtypes = [wintypes.LPCWSTR, wintypes.HANDLE, wintypes.DWORD]
        kernel32.LoadLibraryExW.restype = wintypes.HANDLE
        kernel32.FindResourceW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p]
        kernel32.FindResourceW.restype = wintypes.HANDLE
        kernel32.LoadResource.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel32.LoadResource.restype = wintypes.HANDLE
        kernel32.LockResource.argtypes = [wintypes.HANDLE]
        kernel32.LockResource.restype = wintypes.LPVOID
        kernel32.SizeofResource.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel32.SizeofResource.restype = wintypes.DWORD
        kernel32.FreeLibrary.argtypes = [wintypes.HANDLE]
        kernel32.FreeLibrary.restype = wintypes.BOOL
        
        h_module = kernel32.LoadLibraryExW(dll_path, None, LOAD_LIBRARY_AS_DATAFILE)
        if not h_module:
            error = ctypes.get_last_error()
            _log(f"加载DLL失败，错误码: {error}", "error")
            return None
        
        _log(f"成功加载DLL")
        
        _log("\n尝试提取WAVE资源118...")
        
        resource_combinations = [
            (RT_WAVE, 118),      # 标准音频类型，数字ID
            (RT_WAVE, "118"),    # 标准音频类型，字符串ID
            (20, 118),           # 有时音频资源也可能用数字类型20
            (RT_RCDATA, 118)     # 自定义资源类型，数字ID
        ]
        
        for res_type, res_id in resource_combinations:
            try:
                _log(f"尝试资源类型: {res_type}, ID: {res_id}")
                
                lp_type = ctypes.cast(res_type & 0xFFFF, ctypes.c_wchar_p) if isinstance(res_type, int) else res_type
                lp_name = ctypes.cast(res_id & 0xFFFF, ctypes.c_wchar_p) if isinstance(res_id, int) else res_id
                
                h_res = kernel32.FindResourceW(h_module, lp_name, lp_type)
                if not h_res:
                    continue
                
                res_size = kernel32.SizeofResource(h_module, h_res)
                if not res_size:
                    continue
                
                _log(f"  资源大小: {res_size} 字节")
                
                h_global = kernel32.LoadResource(h_module, h_res)
                if not h_global:
                    continue
                
                lp_void = kernel32.LockResource(h_global)
                if not lp_void:
                    continue
                
                resource_data = ctypes.string_at(lp_void, res_size)
                
                type_str = str(res_type) if isinstance(res_type, int) else res_type
                id_str = str(res_id) if isinstance(res_id, int) else res_id
                output_path = os.path.join(os.path.dirname(dll_path), f"resource_{type_str}_{id_str}.wav")
                
                with open(output_path, "wb") as f:
                    f.write(resource_data)
                
                _log(f"  成功保存资源到: {output_path}", "success")
                
                return {
                    'type': res_type,
                    'id': res_id,
                    'type_str': type_str,
                    'id_str': id_str,
                    'data': resource_data,
                    'size': res_size,
                    'path': output_path
                }
                
            except Exception as e_inner:
                _log(f"  尝试提取时出错: {e_inner}", "error")
        
        _log("\n未能提取到WAVE资源118。", "warning")
        return None
        
    except Exception as e_outer:
        _log(f"解析资源时出错: {e_outer}", "error")
        return None
    finally:
        if 'h_module' in locals() and h_module:
            kernel32.FreeLibrary(h_module)

def replace_resource(dll_path, resource_info, new_wav_path, log_emitter_signal=None):
    """
    替换DLL中的资源
    log_emitter_signal：用于向界面发送日志消息的 PyQt 信号，参数为日志级别和消息文本。
    """
    def _log(message, level="info"):
        if log_emitter_signal:
            log_emitter_signal.emit(level, message)
        else:
            print(f"[{level.upper()}] {message}") # 没有界面信号时输出到控制台

    if not os.path.exists(new_wav_path):
        _log(f"错误: 替换文件 {new_wav_path} 不存在", "error")
        return False
    
    if not resource_info:
        _log("错误: 没有找到原始资源信息", "error")
        return False
    
    try:
        with open(new_wav_path, 'rb') as f:
            new_data = f.read()
        
        _log(f"新WAV文件大小: {len(new_data)} 字节")
        
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        backup_path = f"{dll_path}.backup_{timestamp}"
        
        try:
            shutil.copy2(dll_path, backup_path)
            _log(f"妥了，DLL备份弄好了: {backup_path}", "success")
        except Exception as e_backup:
            _log(f"哎呀，坏了，DLL备份没弄成: {e_backup}", "error")
            QMessageBox.critical(None, "备份弄砸了", f"DLL备份文件没弄好，球了！\n啥错：{e_backup}\n不继续了啊。") 
            return False 
        
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        
        kernel32.BeginUpdateResourceW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL]
        kernel32.BeginUpdateResourceW.restype = wintypes.HANDLE
        kernel32.UpdateResourceW.argtypes = [
            wintypes.HANDLE,     # 更新句柄
            ctypes.c_void_p,     # 资源类型
            ctypes.c_void_p,     # 资源名称
            wintypes.WORD,       # 语言ID
            wintypes.LPVOID,     # 数据指针
            wintypes.DWORD       # 数据长度
        ]
        kernel32.UpdateResourceW.restype = wintypes.BOOL
        kernel32.EndUpdateResourceW.argtypes = [wintypes.HANDLE, wintypes.BOOL]
        kernel32.EndUpdateResourceW.restype = wintypes.BOOL
        
        _log("\n开始更新资源...")
        h_update = kernel32.BeginUpdateResourceW(dll_path, False)
        if not h_update:
            error = ctypes.get_last_error()
            _log(f"开始更新资源失败，错误码: {error}", "error")
            # 更新句柄为空时不能提交或放弃更新，否则会再次报错。
            return False
        
        res_type = resource_info['type']
        lp_type = ctypes.cast(res_type & 0xFFFF, ctypes.c_wchar_p) if isinstance(res_type, int) else res_type
        res_id = resource_info['id']
        lp_name = ctypes.cast(res_id & 0xFFFF, ctypes.c_wchar_p) if isinstance(res_id, int) else res_id
        data_buffer = ctypes.create_string_buffer(new_data)
        
        result = kernel32.UpdateResourceW(
            h_update,
            lp_type,
            lp_name,
            0,  # 默认语言ID
            data_buffer,
            len(new_data)
        )
        
        if not result:
            error = ctypes.get_last_error()
            _log(f"更新资源失败，错误码: {error}", "error")
            kernel32.EndUpdateResourceW(h_update, True) # 放弃本次修改
            return False
        
        result = kernel32.EndUpdateResourceW(h_update, False) # 提交本次修改
        if not result:
            error = ctypes.get_last_error()
            _log(f"完成更新资源失败，错误码: {error}", "error")
            try:
                if os.path.exists(backup_path): 
                    if os.path.exists(dll_path) and not os.path.samefile(dll_path, backup_path):
                        os.remove(dll_path) 
                    shutil.copy2(backup_path, dll_path) 
                    _log(f"更新没弄中，还好从备份 {os.path.basename(backup_path)} 把DLL捣鼓回来了。", "warning")
                else:
                    _log(f"更新没弄中，那个备份文件 {os.path.basename(backup_path)} 也找不着了，DLL可能毁了。", "error")
            except Exception as e_restore:
                 _log(f"警告: 球了，想从备份把DLL捣鼓回来，结果没弄成: {e_restore}", "warning")
            return False
        
        _log(f"中！资源 {resource_info['type_str']}_{resource_info['id_str']} 替换好了！", "success")
        return True
        
    except Exception as e:
        _log(f"替换资源的时候不知道咋回事出了个错: {e}", "error")
        if 'backup_path' in locals() and os.path.exists(backup_path):
            try:
                if os.path.exists(dll_path):
                    if not os.path.samefile(dll_path, backup_path):
                        os.remove(dll_path)
                        shutil.copy2(backup_path, dll_path)
                        _log(f"替换的时候出错了，还好从备份 {os.path.basename(backup_path)} 把DLL捣鼓回来了（旧的被盖了）。", "warning")
                else: 
                    shutil.copy2(backup_path, dll_path)
                    _log(f"替换的时候出错了，原来的DLL文件也找不着了，还好从备份 {os.path.basename(backup_path)} 新建了一个。", "warning")
            except Exception as restore_e:
                _log(f"警告: 球了，想从备份 {os.path.basename(backup_path)} 把DLL捣鼓回来，结果没弄成: {restore_e}", "warning")
        else:
            _log("替换资源的时候不知道咋回事出了个错，备份文件也找不着，DLL可能毁了。", "error")
        return False

# ======================
# ====================== 微信运行状态检查区域 ======================
# ======================
# 替换资源前需要确认微信进程是否仍在运行，避免文件占用或写入风险。
WECHAT_PROCESS_IMAGES = ("WeChat.exe", "Weixin.exe")


def _list_running_process_images():
    """用 Toolhelp32 快照枚举当前进程映像名（小写）。

    比每次都启动 tasklist 子进程快得多，适合 2.5 秒一次的运行状态轮询。
    """
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    TH32CS_SNAPPROCESS = 0x00000002
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_void_p),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.Process32FirstW.restype = wintypes.BOOL
    kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.Process32NextW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snapshot or snapshot == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())

    images = set()
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            images.add(entry.szExeFile.lower())
            ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return images


def get_running_wechat_processes():
    """返回当前正在运行的微信主进程名：3.x 为 WeChat.exe，4.x 为 Weixin.exe。"""
    images = _list_running_process_images()
    return [name for name in WECHAT_PROCESS_IMAGES if name.lower() in images]


def check_wechat_running(app_instance=None):
    """检查微信进程是否正在运行 (仅限Windows)，同时识别 3.x 的 WeChat.exe 与 4.x 的 Weixin.exe。"""
    def _log(message, level="info"):
        if app_instance and hasattr(app_instance, 'log_signal'):
            app_instance.log_signal.emit(level, message)
        else:
            print(f"[CHECK_WECHAT_RUNNING][{level.upper()}] {message}") # 非界面环境下输出到控制台

    try:
        running = get_running_wechat_processes()
        if running:
            _log(f"检测到微信正在运行（{'、'.join(running)}）。", "warning")
            return True
        _log("未检测到微信运行。", "info")
        return False
    except Exception as exc:
        _log(f"检查微信进程失败: {exc}", "error")
        # 进程检查失败时提示用户手动确认，避免静默忽略潜在文件占用风险。
        if app_instance: # 仅在界面环境中弹窗
            QMessageBox.warning(app_instance, "进程检查失败",
                                "无法确认微信是否正在运行。\n为确保安全，请手动关闭微信后再继续操作，或忽略此警告自行承担风险。")
        return False # 警告后允许继续操作

def is_admin_quiet():
    """静默检查当前进程是否管理员权限运行。"""
    if platform.system() != "Windows":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False

def is_wechat_running_quiet():
    """静默检查微信进程是否正在运行（同时识别 WeChat.exe 与 Weixin.exe）。"""
    if platform.system() != "Windows":
        return False
    try:
        return bool(get_running_wechat_processes())
    except Exception:
        return False

def is_file_occupied_quiet(file_path):
    """尽量以可写方式打开文件，失败则认为文件可能被占用。"""
    if not file_path or not os.path.exists(file_path):
        return False
    try:
        with open(file_path, "rb+"):
            return False
    except Exception:
        return True

# ======================
# ====================== 点赞记录辅助函数 ======================
# ======================
def is_ringtone_liked(ringtone_id):
    """检查指定铃声是否已被点赞"""
    try:
        config = configparser.ConfigParser()
        if os.path.exists(CONFIG_FILE):
            config.read(CONFIG_FILE, encoding='utf-8')
            if config.has_section(LIKED_RINGTONES_SECTION):
                return config.has_option(LIKED_RINGTONES_SECTION, str(ringtone_id))
    except Exception as e:
        print(f"检查点赞记录时出错: {e}")
    return False

def record_ringtone_like(ringtone_id, liked=True):
    """记录或删除铃声点赞状态"""
    try:
        config = configparser.ConfigParser()
        if os.path.exists(CONFIG_FILE):
            config.read(CONFIG_FILE, encoding='utf-8')
        
        if not config.has_section(LIKED_RINGTONES_SECTION):
            config.add_section(LIKED_RINGTONES_SECTION)
        
        if liked:
            # 记录点赞时间
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            config.set(LIKED_RINGTONES_SECTION, str(ringtone_id), timestamp)
        else:
            # 删除点赞记录
            if config.has_option(LIKED_RINGTONES_SECTION, str(ringtone_id)):
                config.remove_option(LIKED_RINGTONES_SECTION, str(ringtone_id))
        
        with open(CONFIG_FILE, 'w', encoding='utf-8') as configfile:
            config.write(configfile)
        return True
    except Exception as e:
        print(f"记录点赞状态时出错: {e}")
        return False

# ======================
# ====================== 主窗口与界面交互区域 ======================
# ======================
# 主窗口负责组装界面、响应按钮/拖拽/标签页切换、管理状态栏和日志输出。
# 耗时操作不会直接在主线程执行，而是交给后面的后台线程区域。
class WeChatSoundEditorPyQtApp(QMainWindow):
    # 后台线程写入界面日志的信号。
    # 参数示例：("info", "操作开始。")
    log_signal = pyqtSignal(str, str)
    # 各类后台任务完成后的结果信号。
    extract_finished_signal = pyqtSignal(object) # 发送资源信息或空值
    replace_finished_signal = pyqtSignal(bool)   # 发送替换是否成功
    sound_playback_finished_signal = pyqtSignal(str, bool) # 发送播放文件路径和播放状态
    online_ringtones_fetched_signal = pyqtSignal(list, dict) # 发送铃声列表和分页信息
    online_ringtone_downloaded_signal = pyqtSignal(str, str) # 发送临时文件路径和原始标题
    online_ringtone_like_updated_signal = pyqtSignal(int, int, bool) # 发送铃声ID、最新点赞数和当前用户点赞状态

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"微信提示音修改 {APP_VERSION}") # 设置窗口标题
        self.setWindowIcon(QIcon(resource_path("logo.png"))) # 设置窗口图标

        # 自定义标题栏初始化
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint) 
        self._mouse_press_pos = None
        self._mouse_move_pos = None

        self.setGeometry(100, 100, 800, 700) # 设置初始窗口大小
        self.setMinimumSize(QSize(650, 550)) 

        self.dll_path = ""
        self.new_wav_path = ""
        self.resource_info = None
        self.weixin_notify_entry = None
        self.weixin_sound_entries = {}
        self.current_sound_target = "notify"
        self.pending_apply_sound_target = None
        self.online_ringtone_cache = {}
        self.last_online_fetch_key = None
        self.config = configparser.ConfigParser()
        
        self.log_signal.connect(self._handle_log_message) 
        self._apply_main_theme_qss() # 应用主界面主题

        self._apply_custom_style() 
        self._init_ui()
        self._connect_signals()
        self._check_first_run()
        self._update_button_states() 

        self.online_ringtones_fetched_signal.connect(self._on_online_ringtones_fetched)
        self.online_ringtone_like_updated_signal.connect(self._on_online_ringtone_like_updated)

        # 连接在线铃声页控件信号
        self.refresh_online_button.clicked.connect(self._refresh_button_clicked)
        
        # 添加标签页切换检测
        self.tab_widget.currentChanged.connect(self._on_tab_changed)

        # 尝试自动检测微信资源文件路径
        if not self.dll_path_entry.text(): # 仅在路径为空时自动检测
            self._auto_detect_dll_path()

        self.runtime_status_timer = QTimer(self)
        self.runtime_status_timer.setInterval(2500)
        self.runtime_status_timer.timeout.connect(self._refresh_runtime_status_indicators)
        self.runtime_status_timer.start()
        self._refresh_runtime_status_indicators()

    # -------------------------------------------------------------------------
    # Fluent 渐进迁移区域
    # -------------------------------------------------------------------------
    def _create_fluent_card(self):
        try:
            card = CardWidget()
        except Exception:
            card = QFrame()
            card.setObjectName("card")
        return card

    def _create_nav_button(self, text):
        button = QPushButton(text)
        button.setCheckable(True)
        button.setMinimumHeight(44)
        button.setStyleSheet(
            """
            QPushButton {
                text-align: left;
                padding: 10px 14px;
                border-radius: 12px;
                background-color: rgba(255,255,255,0.65);
                color: #14324a;
                border: 1px solid rgba(15, 102, 213, 0.10);
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: rgba(228,243,255,0.96);
            }
            QPushButton:checked {
                background-color: #0f66d5;
                color: white;
                border: 1px solid #0f66d5;
            }
            """
        )
        return button

    def _get_online_selected_sound_target(self):
        if hasattr(self, 'online_call_button') and self.online_call_button.isChecked():
            return "call_ring"
        return "notify"

    def _set_sound_target_view(self, scope, target, trigger_fetch=True):
        is_call = (target == "call_ring")
        if scope == "local":
            if hasattr(self, 'local_call_button') and hasattr(self, 'local_notify_button'):
                self.local_call_button.setChecked(is_call)
                self.local_notify_button.setChecked(not is_call)
            self._sound_target_changed()
        else:
            if hasattr(self, 'online_call_button') and hasattr(self, 'online_notify_button'):
                self.online_call_button.setChecked(is_call)
                self.online_notify_button.setChecked(not is_call)
            self._update_online_page_header()
            if trigger_fetch:
                self._fetch_online_ringtones(page=1)

    def _create_sound_target_switcher(self, scope):
        switcher_frame = QFrame()
        switcher_frame.setObjectName("target_switcher")
        switcher_layout = QHBoxLayout(switcher_frame)
        switcher_layout.setContentsMargins(10, 10, 10, 10)
        switcher_layout.setSpacing(12)

        notify_button = QPushButton("新消息通知")
        notify_button.setObjectName("segment_button")
        notify_button.setCheckable(True)
        notify_button.setAutoExclusive(True)

        call_button = QPushButton("通话来电铃声")
        call_button.setObjectName("segment_button")
        call_button.setCheckable(True)
        call_button.setAutoExclusive(True)

        switcher_layout.addWidget(notify_button, 1)
        switcher_layout.addWidget(call_button, 1)

        if scope == "local":
            self.local_notify_button = notify_button
            self.local_call_button = call_button
            self.local_notify_button.setChecked(True)
        else:
            self.online_notify_button = notify_button
            self.online_call_button = call_button
            self.online_notify_button.setChecked(True)

        return switcher_frame

    # -------------------------------------------------------------------------
    # 界面主题与全局样式
    # -------------------------------------------------------------------------
    def _apply_main_theme_qss(self):
        """应用一个现代化浅蓝色主题QSS样式表，带有磨砂玻璃效果"""

        # 现代浅蓝色主题
        main_color = "#0070ff"         # 浅蓝色
        main_color_light = "#80c0ea"   # 更浅的蓝色
        main_color_dark = "#0071a7"    # 深蓝色
        
        accent_color = "#0070ff"       # 绿松石色作为点缀
        accent_light = "#80c0ea"       # 浅绿松石色
        
        background_color = "#e5f1ff"   # 超浅蓝色背景 
        panel_bg_color = "#ECFDFF"     # 近白色略带蓝色调的面板背景
        text_color_dark = "#006064"    # 深蓝色文本
        text_color_light = "#FFFFFF"   # 白色文本
        
        border_color_soft = "#B2EBF2"  # 浅蓝色边框
        border_color_focus = "#00BCD4" # 聚焦边框为主蓝色
        
        button_radius = "6px"          # 圆角按钮
        widget_radius = "8px"         # 圆角窗体
        
        # 现代字体
        modern_fonts = "\"Segoe UI\", \"Microsoft YaHei UI\", \"SimHei\", \"Arial\""

        # 磨砂效果主要通过背景色透明度和边框来模拟
        frosted_bg = "rgba(236, 253, 255, 180)" # 半透明背景
        frosted_border = "1px solid rgba(178, 235, 242, 200)" # 半透明边框

        qss = f'''
            QMainWindow {{ 
                background-color: {background_color};
                border-radius: {widget_radius}; 
            }}
            QWidget#central_widget {{
                background-color: {background_color};
            }}
            QWidget#central_widget QWidget {{
                background-color: transparent;
                color: {text_color_dark};
                font-family: {modern_fonts};
                font-size: 9.5pt;
            }}
            /* Custom Title Bar Style */
            QWidget#custom_title_bar {{
                background-color: {main_color}; 
                border-top-left-radius: {widget_radius}; 
                border-top-right-radius: {widget_radius}; 
                height: 30px; 
            }}
            QLabel#app_logo_label {{
                padding-left: 8px;
                padding-right: 8px;
            }}
            QLabel#title_bar_title {{
                color: {text_color_light};
                font-weight: bold;
                font-size: 10pt; 
                padding-left: 5px; 
                background-color: transparent;
            }}
            QPushButton#minimize_button, QPushButton#maximize_button, QPushButton#close_button {{
                background-color: transparent;
                border: none;
                color: {text_color_light}; 
                font-weight: bold;
                font-size: 10pt; 
                width: 30px;  
                height: 30px; 
                padding-bottom: 2px;
            }}
            QPushButton#minimize_button:hover, QPushButton#maximize_button:hover {{
                background-color: {main_color_light};
            }}
            QPushButton#close_button:hover {{
                background-color: #E53935; /* 红色关闭按钮 */
                color: {text_color_light};
            }}
            QPushButton#minimize_button:pressed, QPushButton#maximize_button:pressed {{
                background-color: {main_color_dark};
            }}
            QPushButton#close_button:pressed {{
                background-color: #C62828; /* 更深的红色 */
            }}
            /* End Custom Title Bar Style */

            QLabel {{
                background-color: transparent; 
                color: {text_color_dark}; 
                padding: 0px;
            }}
            QLineEdit {{
                background-color: {frosted_bg}; 
                color: {text_color_dark};
                border: {frosted_border}; 
                border-radius: {button_radius}; 
                padding: 8px 10px;
                min-height: 40px;
                selection-background-color: {main_color_light}; 
                selection-color: {text_color_dark};
            }}
            QLineEdit:focus {{
                border: 1.5px solid {border_color_focus}; 
            }}
            QPushButton {{
                background-color: {main_color}; 
                color: {text_color_light};
                border: none;
                border-radius: {button_radius}; 
                padding: 8px 14px;
                min-height: 40px;
                min-width: 80px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {main_color_light}; 
                color: {text_color_dark};
            }}
            QPushButton:pressed {{
                background-color: {main_color_dark}; 
                color: {text_color_light};
            }}
            QPushButton:disabled {{
                background-color: #CFD8DC; 
                color: #90A4AE; 
                border: none;
            }}
            /* 指定不可用状态与播放按钮一致的风格 */
            QPushButton#replace_button:disabled {{
                background-color: #CFD8DC;
                color: #90A4AE;
                border: none;
            }}
            QPushButton#restore_default_button:disabled {{
                background-color: #CFD8DC;
                color: #90A4AE;
                border: none;
            }}
            
            /* 特殊按钮样式 */
            QPushButton#restore_default_button {{
                background-color: {accent_color};
                border: none;
            }}
            QPushButton#restore_default_button:hover {{
                background-color: {accent_light};
                color: {text_color_dark};
            }}
             QPushButton#replace_button {{ /* 主操作按钮 */
                background-color: {main_color}; 
                border: none;
                font-size: 11pt;
                padding: 8px 15px;
            }}
            QPushButton#replace_button:hover {{
                background-color: {main_color_light};
                color: {text_color_dark};
            }}
            QPushButton#about_button {{
                background-color: {frosted_bg};
                color: {text_color_dark};
                border: {frosted_border};
                min-width: 60px;
                padding: 4px 8px;
            }}
            QPushButton#about_button:hover {{
                background-color: {border_color_soft};
            }}

            QTextEdit {{
                background-color: {frosted_bg};
                color: {text_color_dark};
                border: {frosted_border};
                border-radius: {button_radius};
                font-family: "Consolas", "Courier New", monospace;
                font-size: 9pt; 
                padding: 5px;
            }}
            QComboBox {{
                background-color: {frosted_bg};
                color: {text_color_dark};
                border: {frosted_border};
                border-radius: {button_radius};
                padding: 6px 10px;
                min-height: 38px;
            }}
            QComboBox::drop-down {{
                border: none;
                width: 22px;
            }}
            QStatusBar {{
                background-color: {main_color}; 
                color: {text_color_light};
                padding: 2px;
                border-top: 1px solid {main_color_dark};
                border-bottom-left-radius: {widget_radius}; 
                border-bottom-right-radius: {widget_radius};
            }}
            QStatusBar::item {{
                border: 0px; /* 无边框 */
            }}
            QMessageBox {{
                background-color: {background_color};
            }}
            QMessageBox QLabel {{
                 background-color: transparent;
                 color: {text_color_dark};
                 font-size: 10pt;
            }}
            QMessageBox QPushButton {{
                background-color: {main_color};
                color: {text_color_light};
                border-radius: {button_radius};
                padding: 5px 12px;
                min-width: 70px;
            }}
            QMessageBox QPushButton:hover {{
                background-color: {main_color_light};
                color: {text_color_dark};
            }}
            QFrame[frameShape="4"], QFrame[frameShape="5"] {{ /* HLine and VLine */
                 border: none;
                 background-color: {border_color_soft}; 
            }}
            QTabWidget::pane {{
                border: none;
                background-color: transparent;
                margin-top: 10px;
            }}
            QTabBar::tab {{
                background: rgba(255, 255, 255, 0.72);
                color: {text_color_dark};
                border: 1px solid {border_color_soft};
                border-radius: 12px;
                min-width: 120px;
                min-height: 46px;
                padding: 10px 22px;
                margin-right: 10px;
                font-weight: bold;
            }}
            QTabBar::tab:hover {{
                background: rgba(228, 243, 255, 0.96);
                border-color: {main_color_light};
            }}
            QTabBar::tab:selected {{
                background: {main_color};
                color: {text_color_light};
                border-color: {main_color};
            }}
            
            /* 列表项样式 - 磨砂效果 */
            QScrollArea, QListView, QTreeView, QTableView {{
                background-color: {frosted_bg};
                border: {frosted_border};
                border-radius: {button_radius};
            }}
            
            /* 在线铃声项磨砂效果 */
            QFrame#ringtone_item_frame {{
                background-color: {frosted_bg};
                border: {frosted_border};
                border-radius: {button_radius};
                margin: 5px;
            }}

            /* 通用卡片容器 */
            QFrame#card {{
                background-color: {frosted_bg};
                border: {frosted_border};
                border-radius: {button_radius};
                margin-bottom: 10px;
            }}

            QLabel#section_title {{
                font-size: 12pt;
                font-weight: bold;
                color: {text_color_dark};
                margin-bottom: 6px;
            }}

            /* 徽章标签（模式/提示） */
            QLabel#badge {{
                color: {text_color_light};
                background-color: {main_color};
                border-radius: 10px;
                padding: 2px 8px;
                font-size: 8.5pt;
                min-height: 18px;
            }}

            QLabel#badge.warn {{
                background-color: #FFA000;
            }}

            QLabel#meta {{
                color: #00838F;
                font-size: 9pt;
            }}

            QLabel#page_caption {{
                color: {main_color_dark};
                font-size: 14pt;
                font-weight: bold;
            }}

            QLabel#page_notice {{
                color: {text_color_dark};
                background-color: rgba(255, 255, 255, 0.55);
                border: 1px solid rgba(0, 150, 136, 0.18);
                border-radius: 10px;
                padding: 8px 10px;
                font-size: 9pt;
            }}

            QFrame#target_switcher {{
                background-color: rgba(255, 255, 255, 0.44);
                border: 1px solid rgba(15, 102, 213, 0.12);
                border-radius: 14px;
            }}

            QPushButton#segment_button {{
                background-color: rgba(255, 255, 255, 0.92);
                color: {text_color_dark};
                border: 1px solid rgba(15, 102, 213, 0.16);
                border-radius: 12px;
                min-height: 54px;
                padding: 10px 14px;
                text-align: center;
            }}

            QPushButton#segment_button:hover {{
                background-color: rgba(228, 243, 255, 0.96);
                color: {text_color_dark};
                border: 1px solid rgba(15, 102, 213, 0.28);
            }}

            QPushButton#segment_button:checked {{
                background-color: {main_color};
                color: {text_color_light};
                border: 1px solid {main_color};
            }}
            
            QFrame#ringtone_item_frame:hover {{
                background-color: rgba(220, 255, 255, 220);
                border: 1px solid {main_color_light};
            }}
            
            /* 滚动条现代风格 */
            QScrollBar:vertical {{
                border: none;
                background: {frosted_bg};
                width: 10px;
                margin: 0px;
                border-radius: 5px;
            }}
            
            QScrollBar::handle:vertical {{
                background: {main_color_light};
                min-height: 20px;
                border-radius: 5px;
            }}
            
            QScrollBar::handle:vertical:hover {{
                background: {main_color};
            }}
            
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            
            QScrollBar:horizontal {{
                border: none;
                background: {frosted_bg};
                height: 10px;
                margin: 0px;
                border-radius: 5px;
            }}
            
            QScrollBar::handle:horizontal {{
                background: {main_color_light};
                min-width: 20px;
                border-radius: 5px;
            }}
            
            QScrollBar::handle:horizontal:hover {{
                background: {main_color};
            }}
            
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                width: 0px;
            }}
        '''
        self.setStyleSheet(qss)
        self.update_status_bar_style()


    def _apply_sweet_pastel_theme_qss(self): # 旧主题，当前未使用
        pass
    
    def _apply_dark_theme_qss(self): # 旧主题，当前未使用
        pass

    def _apply_custom_style(self):
        pass

    class MaterialTabBar(QTabBar):
        """Material 风格等宽 TabBar：将每个标签等宽铺满一行。"""
        def tabSizeHint(self, index):
            base = super().tabSizeHint(index)
            try:
                count = max(1, self.count())
                parent_w = self.parent().width() if self.parent() else base.width() * count
                each_w = max(140, int(parent_w / count))
                return QSize(each_w, 44)
            except Exception:
                return QSize(max(140, base.width()), 44)

    # -------------------------------------------------------------------------
    # 主界面、标签页页面和局部控件创建
    # -------------------------------------------------------------------------
    def _init_ui(self):
        self.central_widget = QWidget()
        self.central_widget.setObjectName("central_widget")

        _main_window_layout = QVBoxLayout()
        _main_window_layout.setContentsMargins(0,0,0,0)
        _main_window_layout.setSpacing(0)

        self._create_custom_title_bar()
        _main_window_layout.addWidget(self.custom_title_bar)

        self.tab_widget = QTabWidget()
        self.tab_widget.setTabBarAutoHide(False)
        try:
            self.tab_widget.setTabBar(self.MaterialTabBar())
        except Exception:
            pass
        self.tab_widget.setStyleSheet(
            """
            QTabWidget::pane { border: none; margin-top: 10px; }
            QTabBar { qproperty-drawBase: 0; background: transparent; }
            QTabBar::tab {
                background: rgba(255, 255, 255, 0.72);
                color: #00284d;
                padding: 12px 0;
                margin: 0 10px 0 0;
                min-width: 0;
                min-height: 46px;
                border: 1px solid rgba(15, 102, 213, 0.12);
                border-radius: 12px;
                font-weight: 700;
            }
            QTabBar::tab:hover { color: #0f66d5; background: rgba(228, 243, 255, 0.96); }
            QTabBar::tab:selected { color: #FFFFFF; background: #0f66d5; border-color: #0f66d5; }
            """
        )
        try:
            tab_bar = self.tab_widget.tabBar()
            tab_bar.setExpanding(True)
            tab_bar.setFixedHeight(52)
        except Exception:
            pass
        self._tab_indicator = None

        # 创建并添加标签页
        self.local_operations_tab = QWidget()
        self.online_ringtones_tab = QWidget()
        self.about_tab = QWidget()

        # 将三个标签添加后，强制平均宽度（占满一行）
        self.tab_widget.addTab(self.local_operations_tab, "本地替换")
        self.tab_widget.addTab(self.online_ringtones_tab, "在线铃声")
        self.tab_widget.addTab(self.about_tab, "关于")

        # 填充三个标签页内容
        self._create_local_operations_tab_ui(self.local_operations_tab)
        self._create_online_ringtones_tab_ui(self.online_ringtones_tab)
        self._create_about_tab_ui(self.about_tab)

        _main_window_layout.addWidget(self.tab_widget)
        
        _container_widget = QWidget()
        _container_widget.setLayout(_main_window_layout)
        self.setCentralWidget(_container_widget)
        
        self.status_bar = self.statusBar()
        self.status_bar.showMessage("就绪")

    # 在线铃声标签页界面创建方法
    def _create_online_ringtones_tab_ui(self, tab_widget_item):
        online_tab_layout = QVBoxLayout(tab_widget_item)
        online_tab_layout.setContentsMargins(14, 14, 14, 14)
        online_tab_layout.setSpacing(12)

        self.online_page_header_frame = QFrame()
        self.online_page_header_frame.setObjectName("card")
        self.online_page_header_layout = QVBoxLayout(self.online_page_header_frame)
        self.online_page_header_layout.setContentsMargins(12, 10, 12, 10)
        self.online_page_header_layout.setSpacing(4)
        self.online_page_title_label = QLabel("在线铃声 · 新消息通知")
        self.online_page_title_label.setObjectName("section_title")
        self.online_page_caption_label = QLabel("通知铃声在线页面")
        self.online_page_caption_label.setObjectName("page_caption")
        self.online_page_desc_label = QLabel("浏览、试听、下载用于微信提示音的新消息通知资源。")
        self.online_page_desc_label.setObjectName("meta")
        self.online_page_desc_label.setWordWrap(True)
        self.online_page_notice_label = QLabel("本页只展示新消息通知资源。下载应用后会自动切换到本地替换页的对应页面。")
        self.online_page_notice_label.setObjectName("page_notice")
        self.online_page_notice_label.setWordWrap(True)
        self.online_page_header_layout.addWidget(self.online_page_title_label)
        self.online_page_header_layout.addWidget(self.online_page_caption_label)
        self.online_page_header_layout.addWidget(self.online_page_desc_label)
        self.online_page_header_layout.addWidget(self.online_page_notice_label)
        online_tab_layout.addWidget(self.online_page_header_frame)

        online_switcher_hint = QLabel("选择在线铃声页面")
        online_switcher_hint.setObjectName("section_title")
        online_tab_layout.addWidget(online_switcher_hint)
        self.online_target_switcher = self._create_sound_target_switcher("online")
        online_tab_layout.addWidget(self.online_target_switcher)

        online_controls_frame = QFrame()
        online_controls_frame.setObjectName("card")
        online_controls_frame_layout = QVBoxLayout(online_controls_frame)
        online_controls_frame_layout.setContentsMargins(14, 14, 14, 14)
        online_controls_frame_layout.setSpacing(8)
        online_controls_title = QLabel("筛选与刷新")
        online_controls_title.setObjectName("section_title")
        online_controls_frame_layout.addWidget(online_controls_title)

        online_controls_layout = QHBoxLayout()
        online_controls_layout.setSpacing(10)
        self.sort_by_combo = QComboBox()
        self.sort_by_combo.addItems(["最新上传", "最多下载", "最多点赞", "标题排序"])
        self.sort_by_combo.setToolTip("选择铃声排序方式")
        online_controls_layout.addWidget(QLabel("排序:"))
        online_controls_layout.addWidget(self.sort_by_combo)
        
        self.sort_order_combo = QComboBox()
        self.sort_order_combo.addItems(["降序", "升序"])
        self.sort_order_combo.setToolTip("选择排序顺序")
        online_controls_layout.addWidget(self.sort_order_combo)

        online_controls_layout.addSpacerItem(QSpacerItem(20,10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))

        self.refresh_online_button = QPushButton("🔄 刷新")
        self.refresh_online_button.setToolTip("刷新在线铃声列表")
        online_controls_layout.addWidget(self.refresh_online_button)
        online_controls_frame_layout.addLayout(online_controls_layout)
        online_tab_layout.addWidget(online_controls_frame)

        self.online_list_scroll_area = QScrollArea()
        self.online_list_scroll_area.setWidgetResizable(True)
        self.online_list_widget_container = QWidget()
        self.online_list_grid_layout = QGridLayout(self.online_list_widget_container)
        self.online_list_grid_layout.setSpacing(16)
        self.online_list_grid_layout.setContentsMargins(12, 12, 12, 12)
        self.online_list_grid_layout.setColumnStretch(0, 1)
        self.online_list_grid_layout.setColumnStretch(1, 1)
        self.online_list_scroll_area.setWidget(self.online_list_widget_container)
        online_tab_layout.addWidget(self.online_list_scroll_area)

        online_pagination_layout = QHBoxLayout()
        self.prev_page_button = QPushButton("<< 上一页")
        self.next_page_button = QPushButton("下一页 >>")
        self.page_info_label = QLabel("页码: 1/1")
        online_pagination_layout.addWidget(self.prev_page_button)
        online_pagination_layout.addStretch(1)
        online_pagination_layout.addWidget(self.page_info_label)
        online_pagination_layout.addStretch(1)
        online_pagination_layout.addWidget(self.next_page_button)
        online_tab_layout.addLayout(online_pagination_layout)
        
        self.current_online_page = 1
        self.total_online_pages = 1
        self.current_sort_by_map = {
            "最新上传": "upload_date",
            "最多下载": "download_count",
            "最多点赞": "like_count",
            "标题排序": "title"
        }
        self.current_sort_order_map = {
            "降序": "desc",
            "升序": "asc"
        }
        self.online_sound_type_map = {
            "notify": "新消息通知",
            "call_ring": "通话来电铃声",
        }

    def _create_about_tab_ui(self, tab_widget_item):
        layout = QVBoxLayout(tab_widget_item)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        # 顶部标志图
        top = QHBoxLayout()
        logo_label = QLabel()
        pix = QPixmap(resource_path("logo.png"))
        if not pix.isNull():
            logo_label.setPixmap(pix.scaled(80, 80, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        top.addWidget(logo_label)
        title = QLabel(f"微信提示音修改 {APP_VERSION}")
        title.setStyleSheet("font-size:16pt;font-weight:bold;color:#006064;")
        top.addWidget(title)
        top.addStretch(1)
        layout.addLayout(top)

        # 信息卡片
        info = QFrame()
        info.setObjectName("card")
        info_layout = QVBoxLayout(info)
        info_text = QLabel("""
        本工具用于替换微信提示音：
        目前支持微信3.X和微信4.X的提示音替换，工具将会自动判断版本进行选择。
        本地替换页面和在线铃声页面均已分为“新消息通知”和“通话来电铃声”两个子页面。
        注意：操作前请关闭微信，并以管理员权限运行。
        注意：音频必须为 WAV 格式，采样率 44100
        注意：微信4.X 按 BetterWX 逻辑写入；长度不一致时写入内容会截断或补零，源文件不会被修改。
        用户交流群：1012659079
        用户交流群：1012659079
        用户交流群：1012659079
        用户交流群：1012659079
        通过此工具，您可以轻松自定义您的微信消息提示音。
        本程序为免费软件，请勿倒卖。本程序音频为用户提供，如有侵权，请联系删除。
        bilibili：二C有点二
        软件地址：http://blog.ercer.cn/WTT
        博客：http://blog.ercer.cn
        邮箱：842105949@qq.com

        作者只是个学生，纯属兴趣爱好，方便自己也方便他人，收到bug反馈后，我会尽量及时修复，谢谢。
        """.strip())
        info_text.setWordWrap(True)
        info_layout.addWidget(info_text)
        layout.addWidget(info)
        layout.addStretch(1)

    # -------------------------------------------------------------------------
        # 标签页动画与顶部指示器控制
    # -------------------------------------------------------------------------
    def _animate_tab_change(self, index):
        # 简单的滑动动画：对当前标签页进行水平平移动画
        try:
            current = self.tab_widget.currentWidget()
            if not current:
                return
            geo = current.geometry()
            start_pos = QPoint(self.width(), geo.y()) if index > 0 else QPoint(-self.width(), geo.y())
            current.move(start_pos)
            anim = QPropertyAnimation(current, b"pos", self)
            anim.setDuration(220)
            anim.setStartValue(start_pos)
            anim.setEndValue(QPoint(0, geo.y()))
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.start()
            self._last_tab_anim = anim
        except Exception:
            pass

    def _update_tab_indicator_geometry(self, index):
        try:
            if not self._tab_indicator:
                return
            bar = self.tab_widget.tabBar()
            rect = bar.tabRect(index)
            # 指示器宽度略小于标签宽度，增强细节
            indicator_width = max(40, rect.width() - 20)
            x = rect.x() + (rect.width() - indicator_width) // 2
            y = bar.height() - self._tab_indicator.height()
            self._tab_indicator.setGeometry(QRect(x, y, indicator_width, self._tab_indicator.height()))
            self._tab_indicator.show()
        except Exception:
            pass

    def _move_tab_indicator(self, index):
        try:
            if not self._tab_indicator:
                return
            bar = self.tab_widget.tabBar()
            rect = bar.tabRect(index)
            indicator_width = max(40, rect.width() - 20)
            target_x = rect.x() + (rect.width() - indicator_width) // 2
            y = bar.height() - self._tab_indicator.height()
            anim = QPropertyAnimation(self._tab_indicator, b"geometry", self)
            anim.setDuration(240)
            anim.setStartValue(self._tab_indicator.geometry())
            anim.setEndValue(QRect(target_x, y, indicator_width, self._tab_indicator.height()))
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.start()
            self._tab_indicator_anim = anim
        except Exception:
            pass

    # 本地操作标签页界面创建方法
    def _create_local_operations_tab_ui(self, tab_widget_item):
        local_tab_layout = QVBoxLayout(tab_widget_item)
        local_tab_layout.setContentsMargins(14, 14, 14, 14)
        local_tab_layout.setSpacing(12)

        self.local_page_header_frame = QFrame()
        self.local_page_header_frame.setObjectName("card")
        self.local_page_header_layout = QVBoxLayout(self.local_page_header_frame)
        self.local_page_header_layout.setContentsMargins(12, 10, 12, 10)
        self.local_page_header_layout.setSpacing(4)
        self.local_page_title_label = QLabel("本地替换 · 新消息通知")
        self.local_page_title_label.setObjectName("section_title")
        self.local_page_caption_label = QLabel("通知铃声替换页面")
        self.local_page_caption_label.setObjectName("page_caption")
        self.local_page_desc_label = QLabel("选择微信资源文件与新的 WAV 音频，替换微信的新消息通知声音。")
        self.local_page_desc_label.setObjectName("meta")
        self.local_page_desc_label.setWordWrap(True)
        self.local_page_notice_label = QLabel("本页只处理新消息通知。微信 4.x 下长度不一致时按 BetterWX 逻辑截断或补零写入，源文件不会被修改。")
        self.local_page_notice_label.setObjectName("page_notice")
        self.local_page_notice_label.setWordWrap(True)
        self.local_page_header_layout.addWidget(self.local_page_title_label)
        self.local_page_header_layout.addWidget(self.local_page_caption_label)
        self.local_page_header_layout.addWidget(self.local_page_desc_label)
        self.local_page_header_layout.addWidget(self.local_page_notice_label)
        local_tab_layout.addWidget(self.local_page_header_frame)

        dll_group_layout = QVBoxLayout()
        dll_group_frame = QFrame()
        dll_group_frame.setObjectName("card")
        dll_group_frame_layout = QVBoxLayout(dll_group_frame)
        dll_group_frame_layout.setContentsMargins(14, 14, 14, 14)
        dll_group_frame_layout.setSpacing(10)
        dll_group_label = QLabel("1. 选择或拖入 微信资源 文件")
        dll_group_label.setObjectName("section_title")
        dll_group_frame_layout.addWidget(dll_group_label)

        dll_path_layout = QHBoxLayout()
        self.dll_path_entry = QLineEdit()
        self.dll_path_entry.setPlaceholderText("选择、拖入或自动检测 微信资源文件")
        self.dll_path_entry.setToolTip("微信资源文件 的完整路径，支持文件拖拽")
        self.dll_path_entry.setAcceptDrops(True)
        dll_path_layout.addWidget(self.dll_path_entry, 1)

        self.browse_dll_button = QPushButton("📂 浏览")
        self.browse_dll_button.setToolTip("选择 微信资源 文件")
        dll_path_layout.addWidget(self.browse_dll_button)

        self.auto_detect_dll_button = QPushButton("🔍 检测")
        self.auto_detect_dll_button.setToolTip("尝试自动检测 微信资源文件 文件")
        dll_path_layout.addWidget(self.auto_detect_dll_button)
        dll_group_frame_layout.addLayout(dll_path_layout)
        # 识别结果标签
        mode_row = QHBoxLayout()
        self.detected_mode_label = QLabel("模式: 未检测")
        self.detected_mode_label.setToolTip("显示当前选择的文件类型，以及是否定位到音频文件")
        self.mode_badge_label = QLabel("未检测")
        self.mode_badge_label.setObjectName("badge")
        mode_row.addWidget(QLabel("当前模式:"))
        mode_row.addWidget(self.mode_badge_label)
        mode_row.addStretch(1)
        mode_row.addWidget(self.detected_mode_label)
        dll_group_frame_layout.addLayout(mode_row)

        switcher_hint_label = QLabel("选择本地替换页面")
        switcher_hint_label.setObjectName("section_title")
        dll_group_frame_layout.addWidget(switcher_hint_label)
        self.local_target_switcher = self._create_sound_target_switcher("local")
        dll_group_frame_layout.addWidget(self.local_target_switcher)

        target_row = QHBoxLayout()
        target_row.addWidget(QLabel("当前目标:"))
        target_row.addStretch(1)
        self.sound_target_status_label = QLabel("目标: 新消息通知")
        self.sound_target_status_label.setObjectName("meta")
        target_row.addWidget(self.sound_target_status_label)
        dll_group_frame_layout.addLayout(target_row)

        dll_group_layout.addWidget(dll_group_frame)
        local_tab_layout.addLayout(dll_group_layout)

        local_tab_layout.addWidget(self._create_separator())

        new_wav_group_layout = QVBoxLayout()
        new_wav_frame = QFrame()
        new_wav_frame.setObjectName("card")
        new_wav_frame_layout = QVBoxLayout(new_wav_frame)
        new_wav_frame_layout.setContentsMargins(14, 14, 14, 14)
        new_wav_frame_layout.setSpacing(10)
        new_wav_group_label = QLabel("2. 选择新的提示音文件 (.wav)")
        new_wav_group_label.setObjectName("section_title")
        new_wav_frame_layout.addWidget(new_wav_group_label)

        new_wav_path_layout = QHBoxLayout()
        self.new_wav_path_entry = QLineEdit()
        self.new_wav_path_entry.setPlaceholderText("选择新的 .wav 提示音文件")
        self.new_wav_path_entry.setAcceptDrops(True)
        new_wav_path_layout.addWidget(self.new_wav_path_entry, 1)

        self.browse_new_wav_button = QPushButton("📂 浏览")
        self.browse_new_wav_button.setToolTip("选择新的 .wav 文件")
        new_wav_path_layout.addWidget(self.browse_new_wav_button)

        self.play_new_wav_button = QPushButton("▶️ 播放")
        self.play_new_wav_button.setToolTip("播放选中的新 .wav 文件")
        new_wav_path_layout.addWidget(self.play_new_wav_button)
        # 音频信息预览行（采样率/时长/大小）
        info_row = QHBoxLayout()
        self.wav_meta_label = QLabel("未加载WAV信息")
        self.wav_meta_label.setObjectName("meta")
        info_row.addWidget(self.wav_meta_label)
        info_row.addStretch(1)
        self.wav_check_badge = QLabel("未校验")
        self.wav_check_badge.setObjectName("badge")
        info_row.addWidget(self.wav_check_badge)

        new_wav_frame_layout.addLayout(new_wav_path_layout)
        new_wav_frame_layout.addLayout(info_row)
        new_wav_group_layout.addWidget(new_wav_frame)
        local_tab_layout.addLayout(new_wav_group_layout)
        
        local_tab_layout.addWidget(self._create_separator())

        action_buttons_layout = QHBoxLayout()
        self.replace_button = QPushButton("🔁 执行替换")
        self.replace_button.setObjectName("replace_button")
        self.replace_button.setFixedHeight(42)
        action_buttons_layout.addStretch(1)
        action_buttons_layout.addWidget(self.replace_button)
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setTextVisible(False)
        action_buttons_layout.addStretch(1)
        action_buttons_layout.addWidget(self.progress_bar)
        local_tab_layout.addLayout(action_buttons_layout)

        log_group_layout = QVBoxLayout()
        log_frame = QFrame()
        log_frame.setObjectName("card")
        log_frame_layout = QVBoxLayout(log_frame)
        log_frame_layout.setContentsMargins(14, 14, 14, 14)
        log_frame_layout.setSpacing(8)
        log_label = QLabel("操作日志")
        log_label.setObjectName("section_title")
        log_frame_layout.addWidget(log_label)
        self.log_text_edit = QTextEdit()
        self.log_text_edit.setReadOnly(True)
        self.log_text_edit.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.log_text_edit.setFixedHeight(150)
        log_frame_layout.addWidget(self.log_text_edit)
        log_group_layout.addWidget(log_frame)
        local_tab_layout.addLayout(log_group_layout)

        local_tab_layout.addStretch(1)

        bottom_bar_layout = QHBoxLayout()
        left_bottom_layout = QVBoxLayout()
        left_bottom_layout.setSpacing(4)
        self.default_wav_status_label = QLabel("Default.wav: 未检测")
        self.default_wav_status_label.setToolTip("显示当前目录下 Default.wav 文件的状态")
        left_bottom_layout.addWidget(self.default_wav_status_label)

        runtime_status_layout = QHBoxLayout()
        runtime_status_layout.setSpacing(8)
        self.wechat_runtime_label = QLabel("● 微信检测中")
        self.file_lock_runtime_label = QLabel("● 文件检测中")
        self.admin_runtime_label = QLabel("● 权限检测中")
        runtime_status_layout.addWidget(self.wechat_runtime_label)
        runtime_status_layout.addWidget(self.file_lock_runtime_label)
        runtime_status_layout.addWidget(self.admin_runtime_label)
        runtime_status_layout.addStretch(1)
        left_bottom_layout.addLayout(runtime_status_layout)
        bottom_bar_layout.addLayout(left_bottom_layout)
        bottom_bar_layout.addStretch(1)

        self.restore_default_button = QPushButton("🎵 恢复默认")
        self.restore_default_button.setObjectName("restore_default_button")
        self.restore_default_button.setToolTip("使用 Default.wav 恢复提示音")
        bottom_bar_layout.addWidget(self.restore_default_button)
        local_tab_layout.addLayout(bottom_bar_layout)

    # -------------------------------------------------------------------------
    # 自定义标题栏、窗口拖动和基础界面部件
    # -------------------------------------------------------------------------
    def update_status_bar_style(self):
        # 状态栏在主窗口全局样式下偶尔不会完整刷新。
        # 这里保留独立入口，便于必要时直接对状态栏设置样式。
        if hasattr(self, 'status_bar') and self.status_bar:
            current_qss = self.styleSheet() # 获取主窗口样式表
            # 如后续状态栏样式异常，可在这里直接追加或覆盖状态栏选择器。
            # self.status_bar.setStyleSheet("QStatusBar { background-color: #EEEEEE; color: #333333; } QStatusBar::item { border: 0px; }")
            pass # 当前由全局样式表处理

    def _create_custom_title_bar(self):
        self.custom_title_bar = QWidget()
        self.custom_title_bar.setObjectName("custom_title_bar") 
        title_bar_layout = QHBoxLayout(self.custom_title_bar)
        title_bar_layout.setContentsMargins(0, 0, 0, 0) 
        title_bar_layout.setSpacing(0)

        # 标题栏中的程序标志图
        self.app_logo_label = QLabel()
        self.app_logo_label.setObjectName("app_logo_label")
        logo_pixmap = QPixmap(resource_path("logo.png"))
        if not logo_pixmap.isNull():
            self.app_logo_label.setPixmap(logo_pixmap.scaled(20, 20, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            title_bar_layout.addWidget(self.app_logo_label)

        title_label = QLabel(f"微信提示音修改 {APP_VERSION}") # 标题栏标题同步版本号
        title_label.setObjectName("title_bar_title")
        title_bar_layout.addWidget(title_label)

        title_bar_layout.addStretch()

        self.minimize_button = QPushButton("−") 
        self.minimize_button.setObjectName("minimize_button")
        self.minimize_button.setToolTip("最小化")
        self.minimize_button.clicked.connect(self.showMinimized)
        title_bar_layout.addWidget(self.minimize_button)

        self.maximize_button = QPushButton("□") 
        self.maximize_button.setObjectName("maximize_button")
        self.maximize_button.setToolTip("最大化/还原")
        self.maximize_button.clicked.connect(self._toggle_maximize_restore)
        title_bar_layout.addWidget(self.maximize_button)

        self.close_button = QPushButton("✕") 
        self.close_button.setObjectName("close_button")
        self.close_button.setToolTip("关闭")
        self.close_button.clicked.connect(self.close)
        title_bar_layout.addWidget(self.close_button)

    def _toggle_maximize_restore(self):
        if self.isMaximized():
            self.showNormal()
            # self.maximize_button.setText("□") # 也可以替换为图标
        else:
            self.showMaximized()
            # self.maximize_button.setText("❐") # 也可以替换为图标

    # 鼠标事件和分隔线创建方法保持在标题栏区域内。
    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton and self.custom_title_bar.underMouse():
            self._mouse_press_pos = event.globalPosition().toPoint()
            self._mouse_move_pos = event.globalPosition().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if event.buttons() == Qt.MouseButton.LeftButton and self._mouse_press_pos is not None:
            if self.isMaximized(): # 最大化状态下不拖动窗口
                return
            delta = event.globalPosition().toPoint() - self._mouse_move_pos
            self.move(self.pos() + delta)
            self._mouse_move_pos = event.globalPosition().toPoint()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._mouse_press_pos = None
            self._mouse_move_pos = None
        super().mouseReleaseEvent(event)

    def _create_separator(self):
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        return separator
        
    # -------------------------------------------------------------------------
    # 信号绑定、按钮状态和基础交互
    # -------------------------------------------------------------------------
    def _connect_signals(self):
        # 微信资源文件区域
        self.browse_dll_button.clicked.connect(self._browse_dll_file)
        self.auto_detect_dll_button.clicked.connect(self._auto_detect_dll_path)
        self.dll_path_entry.textChanged.connect(self._dll_path_changed)
        self.dll_path_entry.dragEnterEvent = self._dll_drag_enter_event
        self.dll_path_entry.dropEvent = self._dll_drop_event
        self.new_wav_path_entry.dragEnterEvent = self._wav_drag_enter_event
        self.new_wav_path_entry.dropEvent = self._wav_drop_event

        # 新音频区域
        self.browse_new_wav_button.clicked.connect(self._browse_new_wav_file)
        self.new_wav_path_entry.textChanged.connect(self._new_wav_path_changed)
        self.play_new_wav_button.clicked.connect(self._play_new_wav)
        self.local_notify_button.clicked.connect(lambda: self._set_sound_target_view("local", "notify", trigger_fetch=False))
        self.local_call_button.clicked.connect(lambda: self._set_sound_target_view("local", "call_ring", trigger_fetch=False))

        # 主操作区域
        self.replace_button.clicked.connect(self._start_replace_thread)

        # 底部区域
        self.restore_default_button.clicked.connect(self._restore_default_sound)

        # 后台线程完成信号
        self.extract_finished_signal.connect(self._on_silent_extract_finished)
        self.replace_finished_signal.connect(self._on_replace_finished)
        self.sound_playback_finished_signal.connect(self._on_sound_playback_finished)
        self.online_ringtones_fetched_signal.connect(self._on_online_ringtones_fetched)
        self.online_ringtone_downloaded_signal.connect(self._on_online_ringtone_downloaded) # 确保在线铃声下载完成后有处理入口
        self.online_ringtone_like_updated_signal.connect(self._on_online_ringtone_like_updated)

        # 连接在线铃声页控件信号
        self.refresh_online_button.clicked.connect(self._refresh_button_clicked)
        self.prev_page_button.clicked.connect(lambda: self._fetch_online_ringtones(page=self.current_online_page - 1))
        self.next_page_button.clicked.connect(lambda: self._fetch_online_ringtones(page=self.current_online_page + 1))
        self.sort_by_combo.currentIndexChanged.connect(lambda: self._fetch_online_ringtones(page=1))
        self.sort_order_combo.currentIndexChanged.connect(lambda: self._fetch_online_ringtones(page=1))
        self.online_notify_button.clicked.connect(lambda: self._set_sound_target_view("online", "notify", trigger_fetch=True))
        self.online_call_button.clicked.connect(lambda: self._set_sound_target_view("online", "call_ring", trigger_fetch=True))

        # 在线铃声页初次显示时触发加载。
        # self.tab_widget.currentChanged.connect(self._on_tab_changed) # 上方已经连接过
        if self.tab_widget.currentIndex() == 1: # 如果在线铃声页已经处于激活状态
            self._fetch_online_ringtones()
        # 其他情况由标签页切换逻辑负责触发加载。
        self._update_local_page_header()
        self._update_online_page_header()

    def _show_about_dialog(self):
        about_text = (
            f"<b>微信提示音修改 {APP_VERSION}</b><br><br>"
            "本程序用于提取和替换微信的提示音文件。<br>"
            "通过此工具，您可以轻松自定义您的微信消息提示音。<br><br>"
            "<b>本程序为免费软件，请勿倒卖。</b><br>本程序音频为用户提供，如有侵权，请联系删除。<br>"
            "作者: 叫我彭文凤<br>" 
            "bilibili：叫我彭文凤<br>" 
            "博客：blog.ercer.cn<br>" 
            "邮箱：1234567890@qq.com<br>" 
        )
        
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("关于 微信提示音修改")
        msg_box.setTextFormat(Qt.TextFormat.RichText) # 允许使用 <b> 等富文本标签
        msg_box.setText(about_text)
        
        logo_pixmap = QPixmap(resource_path("logo.png"))
        if not logo_pixmap.isNull():
            msg_box.setIconPixmap(logo_pixmap.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            msg_box.setIcon(QMessageBox.Icon.Information) # 默认提示图标

        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg_box.exec()

    # 下面是路径变化、按钮状态和资源操作等主流程方法。
    # 如版本号出现在引导文案等位置，也应同步使用顶部版本号变量。
    def _update_button_states(self):
        dll_exists_and_valid = bool(self.dll_path and os.path.exists(self.dll_path) and self.dll_path.lower().endswith('.dll'))
        is_weixin_4x = bool(self.dll_path and os.path.basename(self.dll_path).lower() == 'weixin.dll')
        selected_target = self._get_selected_sound_target()
        resource_info_available = self.resource_info is not None  # 旧版微信资源文件，对应 3.x 资源
        selected_weixin_entry = self._get_selected_weixin_sound_entry()
        weixin_sound_available = selected_weixin_entry is not None  # 新版微信资源文件，对应 4.x 目标声音资源
        new_wav_exists = bool(self.new_wav_path and os.path.exists(self.new_wav_path) and self.new_wav_path.lower().endswith('.wav'))
        default_wav_exists = os.path.exists(resource_path("Default.wav"))
        local_target_supported = is_weixin_4x or selected_target == "notify"
        can_operate = dll_exists_and_valid and local_target_supported and ((resource_info_available and not is_weixin_4x) or (weixin_sound_available and is_weixin_4x))

        self.replace_button.setEnabled(can_operate and new_wav_exists)
        
        self.play_new_wav_button.setEnabled(new_wav_exists)
        
        self.restore_default_button.setEnabled(can_operate and default_wav_exists)
        self.default_wav_status_label.setText(f"Default.wav: {'✅ 存在' if default_wav_exists else '❌ 未找到'}")
        self._update_sound_target_status()

    def _get_selected_sound_target(self):
        if hasattr(self, 'local_call_button') and self.local_call_button.isChecked():
            return "call_ring"
        if hasattr(self, 'local_notify_button') and self.local_notify_button.isChecked():
            return "notify"
        return self.current_sound_target

    def _get_selected_weixin_sound_entry(self):
        target = self._get_selected_sound_target()
        return self.weixin_sound_entries.get(target) if isinstance(self.weixin_sound_entries, dict) else None

    def _get_selected_sound_target_label(self):
        target = self._get_selected_sound_target()
        info = WEIXIN_SOUND_TARGETS.get(target, WEIXIN_SOUND_TARGETS["notify"])
        return info["label"]

    def _update_sound_target_status(self):
        if not hasattr(self, 'sound_target_status_label'):
            return
        target = self._get_selected_sound_target()
        info = WEIXIN_SOUND_TARGETS.get(target, WEIXIN_SOUND_TARGETS["notify"])
        entry = self._get_selected_weixin_sound_entry()
        is_weixin_4x = bool(self.dll_path and os.path.basename(self.dll_path).lower() == 'weixin.dll')
        if not is_weixin_4x and target == "call_ring":
            self.sound_target_status_label.setText("目标: 通话来电铃声 仅支持微信4.x")
        elif entry:
            self.sound_target_status_label.setText(f"目标: {info['label']} 已定位 0x{entry.get('length', 0):08X}")
        else:
            self.sound_target_status_label.setText(f"目标: {info['label']} 未定位")

    def _sound_target_changed(self, *_args):
        self.current_sound_target = self._get_selected_sound_target()
        self._update_local_page_header()
        self._update_sound_target_status()
        self._update_button_states()

    def _update_local_page_header(self, *_args):
        if not hasattr(self, 'local_page_title_label'):
            return
        if self._get_selected_sound_target() == "call_ring":
            self.local_page_title_label.setText("本地替换 · 通话来电铃声")
            self.local_page_caption_label.setText("来电铃声替换页面")
            self.local_page_desc_label.setText("选择微信资源文件与新的 WAV 音频，替换微信 4.x 的通话来电铃声。长度不一致时按 BetterWX 逻辑截断或补零写入。")
            self.local_page_notice_label.setText("本页只处理通话来电铃声。当前规则与 BetterWX 的 Sound 3 定位逻辑一致；源 WAV 文件不会被修改。")
        else:
            self.local_page_title_label.setText("本地替换 · 新消息通知")
            self.local_page_caption_label.setText("通知铃声替换页面")
            self.local_page_desc_label.setText("选择微信资源文件与新的 WAV 音频，替换微信的新消息通知声音。微信 4.x 下长度不一致时按 BetterWX 逻辑截断或补零写入。")
            self.local_page_notice_label.setText("本页只处理新消息通知。微信 3.x 与 4.x 都可进入此页；源 WAV 文件不会被修改。")

    def _update_online_page_header(self, *_args):
        if not hasattr(self, 'online_page_title_label'):
            return
        if self._get_online_selected_sound_target() == "call_ring":
            self.online_page_title_label.setText("在线铃声 · 通话来电铃声")
            self.online_page_caption_label.setText("来电铃声在线页面")
            self.online_page_desc_label.setText("浏览、试听、下载用于微信 4.x 通话来电铃声的在线资源，下载应用后会自动切换到对应本地页面。")
            self.online_page_notice_label.setText("本页只显示通话来电铃声资源。下载后会自动切换到本地替换页的“通话来电铃声”页面。")
        else:
            self.online_page_title_label.setText("在线铃声 · 新消息通知")
            self.online_page_caption_label.setText("通知铃声在线页面")
            self.online_page_desc_label.setText("浏览、试听、下载用于微信新消息通知的在线资源，下载应用后会自动切换到对应本地页面。")
            self.online_page_notice_label.setText("本页只显示新消息通知资源。下载后会自动切换到本地替换页的“新消息通知”页面。")

    def _set_runtime_badge(self, label_widget, is_ok, ok_text, bad_text, unknown=False, unknown_text=None):
        if unknown:
            label_widget.setText(f"● {unknown_text or bad_text}")
            label_widget.setStyleSheet("color: #E65100; background-color: rgba(255, 243, 224, 0.95); border: 1px solid rgba(230, 81, 0, 0.18); border-radius: 10px; padding: 3px 8px; font-weight: bold;")
        elif is_ok:
            label_widget.setText(f"● {ok_text}")
            label_widget.setStyleSheet("color: #2E7D32; background-color: rgba(232, 245, 233, 0.96); border: 1px solid rgba(46, 125, 50, 0.18); border-radius: 10px; padding: 3px 8px; font-weight: bold;")
        else:
            label_widget.setText(f"● {bad_text}")
            label_widget.setStyleSheet("color: #C62828; background-color: rgba(255, 235, 238, 0.96); border: 1px solid rgba(198, 40, 40, 0.18); border-radius: 10px; padding: 3px 8px; font-weight: bold;")

    def _refresh_runtime_status_indicators(self):
        if not hasattr(self, 'wechat_runtime_label'):
            return
        wechat_running = is_wechat_running_quiet()
        is_admin_now = is_admin_quiet()
        dll_exists = bool(self.dll_path and os.path.exists(self.dll_path))
        file_occupied = is_file_occupied_quiet(self.dll_path) if dll_exists else False

        self._set_runtime_badge(self.wechat_runtime_label, not wechat_running, "微信已关", "微信运行中")
        self._set_runtime_badge(self.file_lock_runtime_label, not file_occupied, "文件空闲", "文件占用", unknown=not dll_exists, unknown_text="未选文件")
        self._set_runtime_badge(self.admin_runtime_label, is_admin_now, "管理员", "非管理员")


    def _dll_path_changed(self, text):
        self.dll_path = text.strip()
        self.resource_info = None
        self.weixin_notify_entry = None
        self.weixin_sound_entries = {}
        self.log_signal.emit("info", f"资源文件 路径已更改为: {self.dll_path}")
        if self.dll_path and os.path.exists(self.dll_path) and self.dll_path.lower().endswith('.dll'):
            base = os.path.basename(self.dll_path).lower()
            if base == 'weixin.dll':
                self.log_signal.emit("info", "检测到 新版微信资源文件标识，使用4.x扫描模式。")
                self._start_weixin_silent_scan()
                if hasattr(self, 'detected_mode_label'):
                    self.detected_mode_label.setText("模式: 微信4.X")
                if hasattr(self, 'mode_badge_label'):
                    self.mode_badge_label.setText("新版微信4.X")
            else:
                self.log_signal.emit("info", f"有效DLL路径，尝试静默提取资源信息...")
                self._start_silent_extract_thread()
                if hasattr(self, 'detected_mode_label'):
                    self.detected_mode_label.setText("模式: 微信3.X")
                if hasattr(self, 'mode_badge_label'):
                    self.mode_badge_label.setText("旧版微信3.X")
        else:
            if self.dll_path:
                self.log_signal.emit("warning", f"指定的资源文件路径无效或文件不存在: {self.dll_path}")
            else:
                self.log_signal.emit("info", "资源文件 路径已清空。")
            if hasattr(self, 'detected_mode_label'):
                self.detected_mode_label.setText("模式: 未检测")
            if hasattr(self, 'mode_badge_label'):
                self.mode_badge_label.setText("未检测")
        self._update_button_states()

    def _dll_drag_enter_event(self, event):
        self._base_drag_enter_event(event, ".dll")

    def _wav_drag_enter_event(self, event):
        self._base_drag_enter_event(event, ".wav")

    def _dll_drop_event(self, event):
        if event.mimeData().hasUrls():
            url = event.mimeData().urls()[0]
            if url.isLocalFile():
                file_path = url.toLocalFile()
                if file_path.lower().endswith(".dll"):
                    self.dll_path_entry.setText(file_path)
                    event.acceptProposedAction()
                    return
        event.ignore()

    def _wav_drop_event(self, event):
        if event.mimeData().hasUrls():
            url = event.mimeData().urls()[0]
            if url.isLocalFile():
                file_path = url.toLocalFile()
                if file_path.lower().endswith(".wav"):
                    self.new_wav_path_entry.setText(file_path)
                    event.acceptProposedAction()
                    return
        event.ignore()

    # -------------------------------------------------------------------------
    # 本地微信资源扫描、提取、替换和恢复默认声音
    # -------------------------------------------------------------------------
    def _start_silent_extract_thread(self):
        if not self.dll_path or not os.path.exists(self.dll_path):
            return
        self.log_signal.emit("info", f"(后台) 开始提取 '{os.path.basename(self.dll_path)}' 的资源信息...")
        self.replace_button.setEnabled(False)
        if hasattr(self, 'progress_bar'):
            self.progress_bar.setVisible(True)
        self.status_bar.showMessage(f"正在分析 {os.path.basename(self.dll_path)}...")

        self.extract_worker = ExtractThread(self.dll_path, self)
        self.extract_worker.extract_finished.connect(self._on_silent_extract_finished)
        self.extract_worker.log_signal.connect(self.log_signal.emit)
        self.extract_worker.start()

    def _start_weixin_silent_scan(self):
        if not self.dll_path or not os.path.exists(self.dll_path):
            return
        self.log_signal.emit("info", f"(后台) 开始扫描 新版微信资源文件的 内置WAV...")
        self.replace_button.setEnabled(False)
        if hasattr(self, 'progress_bar'):
            self.progress_bar.setVisible(True)
        self.status_bar.showMessage("正在扫描 新版微信资源文件...")

        self.weixin_scan_worker = WeixinScanThread(self.dll_path, self)
        self.weixin_scan_worker.scan_finished.connect(self._on_weixin_scan_finished)
        self.weixin_scan_worker.log_signal.connect(self.log_signal.emit)
        self.weixin_scan_worker.start()

    def _on_weixin_scan_finished(self, sound_entries):
        self.weixin_sound_entries = sound_entries if isinstance(sound_entries, dict) else {}
        self.weixin_notify_entry = self.weixin_sound_entries.get("notify")
        if self.weixin_sound_entries:
            located = []
            for target, entry in self.weixin_sound_entries.items():
                info = WEIXIN_SOUND_TARGETS.get(target, {"label": target})
                located.append(f"{info['label']}(Sound {entry.get('index')} len=0x{entry.get('length',0):08X})")
            self.log_signal.emit("success", "新版微信资源文件声音已定位: " + "，".join(located))
        else:
            self.log_signal.emit("error", "未找到 新版微信资源文件 中的可替换声音。")
        self.status_bar.showMessage("就绪", 3000)
        if hasattr(self, 'progress_bar'):
            self.progress_bar.setVisible(False)
        self._update_sound_target_status()
        self._update_button_states()

    def _on_silent_extract_finished(self, resource_info):
        self.resource_info = resource_info
        if resource_info:
            self.log_signal.emit("success", f"(后台) '{os.path.basename(self.dll_path)}' 的资源信息提取成功。")
        else:
            self.log_signal.emit("error", f"(后台) '{os.path.basename(self.dll_path)}' 的资源信息提取失败。")
        self.status_bar.showMessage("就绪", 3000)
        if hasattr(self, 'progress_bar'):
            self.progress_bar.setVisible(False)
        self._update_button_states() 

    def _start_replace_thread(self):
        if check_wechat_running(self):
            QMessageBox.critical(self, "操作被阻止", "检测到微信正在运行！\n请先完全关闭微信后再执行替换操作。")
            self.log_signal.emit("error", "替换操作被阻止：微信正在运行。")
            return

        # 新版微信资源文件 4.x 路径处理
        base = os.path.basename(self.dll_path).lower() if self.dll_path else ""
        if base == 'weixin.dll':
            selected_entry = self._get_selected_weixin_sound_entry()
            selected_label = self._get_selected_sound_target_label()
            if not selected_entry:
                QMessageBox.warning(self, "错误", f"未定位到 新版微信资源文件的 {selected_label}，无法替换。")
                self.log_signal.emit("error", f"替换失败：新版微信资源文件的 {selected_label} 未定位。")
                return
        else:
            selected_entry = None
            selected_label = "新消息通知"
            if self._get_selected_sound_target() == "call_ring":
                QMessageBox.warning(self, "错误", "旧版微信资源文件仅支持新消息通知，不支持通话来电铃声页面。")
                self.log_signal.emit("error", "替换失败：旧版微信资源文件不支持通话来电铃声。")
                return
            if not self.resource_info:
                QMessageBox.warning(self, "错误", "原始资源信息尚未成功加载！\n请确保已正确选择资源文件文件，并等待其信息自动提取完成。")
                self.log_signal.emit("error", "替换失败：缺少资源文件的资源信息。")
                return
        if not self.new_wav_path or not os.path.exists(self.new_wav_path):
            QMessageBox.warning(self, "错误", "请先选择一个有效的新 .wav 文件！")
            self.log_signal.emit("error", "替换失败：新WAV文件路径无效。")
            return
        self.log_signal.emit("info", f"开始替换资源 {self.dll_path} 使用 {self.new_wav_path}")
        self.replace_button.setEnabled(False)
        if hasattr(self, 'progress_bar'):
            self.progress_bar.setVisible(True)
        if base == 'weixin.dll':
            self.replace_worker = WeixinReplaceThread(self.dll_path, selected_entry, self.new_wav_path, self, selected_label)
            self.replace_worker.replace_finished.connect(self._on_replace_finished)
            self.replace_worker.log_signal.connect(self.log_signal.emit)
            self.replace_worker.start()
        else:
            self.replace_worker = ReplaceThread(self.dll_path, self.resource_info, self.new_wav_path, self)
            self.replace_worker.replace_finished.connect(self._on_replace_finished)
            self.replace_worker.log_signal.connect(self.log_signal.emit)
            self.replace_worker.start()

    def _on_replace_finished(self, success):
        if success:
            self.log_signal.emit("success", "资源替换成功！请重启微信生效。")
            QMessageBox.information(self, "成功", "提示音已成功替换！\n请重启微信以应用更改。")
        else:
            self.log_signal.emit("error", "资源替换失败。相关DLL备份可能已创建或恢复。")
            QMessageBox.critical(self, "失败", "提示音替换失败。\n查看日志获取更多信息。如果创建了备份，它将带有时间戳。")
        if hasattr(self, 'progress_bar'):
            self.progress_bar.setVisible(False)
        self._update_button_states()

    def _restore_default_sound(self):
        if check_wechat_running(self):
            QMessageBox.critical(self, "操作被阻止", "检测到微信正在运行！\n请先完全关闭微信后再恢复默认提示音。")
            self.log_signal.emit("error", "恢复默认操作被阻止：微信正在运行。")
            return

        default_wav_path = resource_path("Default.wav")
        if not os.path.exists(default_wav_path):
            QMessageBox.warning(self, "文件缺失", f"未在当前目录找到 '{default_wav_path}' 文件。\n无法恢复默认提示音。")
            self.log_signal.emit("error", f"恢复默认失败：'{default_wav_path}' 未找到。")
            return
        
        if not self.dll_path or not os.path.exists(self.dll_path) or not self.dll_path.lower().endswith('.dll'):
            QMessageBox.warning(self, "资源文件无效", "请先选择一个有效的 微信资源文件。")
            self.log_signal.emit("error", "恢复默认失败：资源文件路径无效。")
            return
            
        base = os.path.basename(self.dll_path).lower()
        if base == 'weixin.dll':
            selected_entry = self._get_selected_weixin_sound_entry()
            selected_label = self._get_selected_sound_target_label()
            if not selected_entry:
                QMessageBox.warning(self, "资源信息缺失", f"未定位到 新版微信资源文件的 {selected_label}。")
                self.log_signal.emit("error", f"恢复默认失败：新版微信资源文件的 {selected_label} 未定位。")
                return
        else:
            selected_entry = None
            selected_label = "新消息通知"
            if self._get_selected_sound_target() == "call_ring":
                QMessageBox.warning(self, "资源信息缺失", "旧版微信资源文件仅支持新消息通知，不支持通话来电铃声页面。")
                self.log_signal.emit("error", "恢复默认失败：旧版微信资源文件不支持通话来电铃声。")
                return
            if not self.resource_info:
                QMessageBox.warning(self, "资源信息缺失", "未能获取微信资源文件的内部资源信息。\n请确保选择正确且信息已自动提取。")
                self.log_signal.emit("error", "恢复默认失败：缺少微信资源文件的资源信息。")
                return

        reply = QMessageBox.question(self, "确认恢复默认", 
                                     f"确定要使用 '{default_wav_path}' 文件中的声音替换 \n'{os.path.basename(self.dll_path)}' 中的 {selected_label} 吗？",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, 
                                     QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No:
            self.log_signal.emit("info", "用户取消了恢复默认操作。")
            return # 此处必须直接返回，避免继续执行后续逻辑
    
        self.log_signal.emit("info", f"开始使用 '{default_wav_path}' 恢复默认提示音到 '{self.dll_path}'...")
        
        self.replace_button.setEnabled(False) 
        self.restore_default_button.setEnabled(False) 

        if base == 'weixin.dll':
            self.replace_worker = WeixinReplaceThread(self.dll_path, selected_entry, default_wav_path, self, selected_label)
            self.replace_worker.replace_finished.connect(self._on_replace_finished)
            self.replace_worker.log_signal.connect(self.log_signal.emit)
            self.replace_worker.start()
        else:
            self.replace_worker = ReplaceThread(self.dll_path, self.resource_info, default_wav_path, self)
            self.replace_worker.replace_finished.connect(self._on_replace_finished)
            self.replace_worker.log_signal.connect(self.log_signal.emit)
            self.replace_worker.start()

    def _update_default_wav_status(self): 
        default_wav_exists = os.path.exists(resource_path("Default.wav"))
        self.default_wav_status_label.setText(f"Default.wav: {'✅ 存在' if default_wav_exists else '❌ 未找到'}")
        self._update_button_states() 

    # -------------------------------------------------------------------------
    # 首次运行引导、关闭事件和音频元信息展示
    # -------------------------------------------------------------------------
    def _check_first_run(self):
        first_run_completed = False
        self._update_default_wav_status() 

        if os.path.exists(CONFIG_FILE):
            self.config.read(CONFIG_FILE, encoding='utf-8')
            if self.config.has_section(FIRST_RUN_SECTION) and self.config.has_option(FIRST_RUN_SECTION, FIRST_RUN_KEY):
                first_run_completed = self.config.getboolean(FIRST_RUN_SECTION, FIRST_RUN_KEY)

        if not first_run_completed:
            self._show_tutorial() # 如关于页面已覆盖说明，可后续简化引导内容
            if not self.config.has_section(FIRST_RUN_SECTION):
                self.config.add_section(FIRST_RUN_SECTION)
            self.config.set(FIRST_RUN_SECTION, FIRST_RUN_KEY, "true")
            with open(CONFIG_FILE, 'w', encoding='utf-8') as configfile:
                self.config.write(configfile)

    def _show_tutorial(self): # 首次运行引导，可按需要继续简化
        QMessageBox.information(self, "欢迎使用",
                                f"欢迎使用 微信提示音修改 {APP_VERSION}！\n\n"
                                "使用步骤：\n"
                                "1. 选择或自动检测 微信资源文件。\n"
                                "2. 按页面选择“新消息通知”或“通话来电铃声”。\n"
                                "3. 资源信息会自动提取或扫描。\n"
                                "4. 选择一个新的 .wav 文件作为提示音。\n"
                                "5. 点击执行替换按钮。\n"
                                "6. 重启微信使新提示音生效。\n\n"
                                "详情请查看关于页面。",
                                QMessageBox.StandardButton.Ok)


    def closeEvent(self, event):
        reply = QMessageBox.question(self, '退出程序',
                                     "确定要退出吗?", 
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, 
                                     QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            event.accept()
        else:
            event.ignore()

    def _new_wav_path_changed(self, text):
        self.new_wav_path = text.strip()
        self.log_signal.emit("info", f"新WAV文件路径更改为: {self.new_wav_path}")
        self._update_button_states()
        self._update_default_wav_status() 
        # 更新音频元信息徽章
        self._update_wav_meta_badge()

    def _update_wav_meta_badge(self):
        try:
            if self.new_wav_path and os.path.exists(self.new_wav_path):
                size = os.path.getsize(self.new_wav_path)
                size_kb = size / 1024
                
                # 获取音频时长和采样率
                duration = 0
                rate = 0
                try:
                    with wave.open(self.new_wav_path, 'rb') as wav_file:
                        frames = wav_file.getnframes()
                        rate = wav_file.getframerate()
                        if rate > 0:
                            duration = frames / rate
                except Exception:
                    # 如果音频模块失败，尝试手动解析文件头
                    try:
                        with open(self.new_wav_path, 'rb') as wf:
                            header = wf.read(0x2C)
                            if len(header) >= 0x1C and header[:4] == b'RIFF' and header[8:12] == b'WAVE':
                                rate = int.from_bytes(header[0x18:0x1C], 'little')
                    except Exception:
                        pass
                
                # 检查文件大小和时长限制
                size_limit_kb = 89.8
                duration_limit_sec = 0.533
                
                warnings = []
                if size_kb > size_limit_kb:
                    warnings.append("大小过大")
                if duration > duration_limit_sec:
                    warnings.append("时长过长")
                
                # 显示基本信息
                rate_str = f"{rate}Hz" if rate else "未知"
                duration_str = f"{duration:.3f}秒" if duration > 0 else "未知"
                self.wav_meta_label.setText(f"大小: {size_kb:.1f} KB | 时长: {duration_str} | 采样率: {rate_str}")
                
                # 设置状态徽章
                if warnings:
                    warning_text = " ".join(warnings) + " 会被微信自动截断"
                    self.wav_check_badge.setText(warning_text)
                    self.wav_check_badge.setStyleSheet("background-color: #f44336; color: white;")  # 红色背景
                elif rate == 44100:
                    self.wav_check_badge.setText("✅ 格式正确")
                    self.wav_check_badge.setStyleSheet("")  # 恢复默认样式
                else:
                    self.wav_check_badge.setText("采样率建议44100Hz")
                    self.wav_check_badge.setStyleSheet("")  # 恢复默认样式
            else:
                self.wav_meta_label.setText("未加载WAV信息")
                self.wav_check_badge.setText("未校验")
                self.wav_check_badge.setStyleSheet("")  # 恢复默认样式
        except Exception as e:
            self.wav_meta_label.setText("解析失败")
            self.wav_check_badge.setText("未校验")
            self.wav_check_badge.setStyleSheet("")  # 恢复默认样式

    # -------------------------------------------------------------------------
    # 文件选择、自动路径检测和本地音频试听
    # -------------------------------------------------------------------------
    def _browse_dll_file(self):
        self.log_signal.emit("info", "浏览微信资源文件...")
        filePath, _ = QFileDialog.getOpenFileName(self, "选择 微信资源文件", self.dll_path or os.path.expanduser("~"), "DLL 文件 (*.dll);;所有文件 (*)")
        if filePath:
            self.dll_path_entry.setText(filePath) 
            self.log_signal.emit("success", f"已选择DLL: {filePath}")
        else:
            self.log_signal.emit("info", "未选择DLL文件。")

    def _auto_detect_dll_path(self):
        self.log_signal.emit("info", "开始自动检测 微信资源文件...")
        program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:/Program Files (x86)")
        program_files = os.environ.get("ProgramFiles", r"C:/Program Files")
        user_home = Path(os.path.expanduser("~"))

        base_paths_to_check = [
            Path(program_files_x86) / "Tencent" / "WeChat",
            Path(program_files) / "Tencent" / "WeChat",
            Path(program_files) / "Tencent" / "Weixin",
            user_home / "AppData" / "Local" / "Programs" / "WeChat",
            user_home / "AppData" / "Roaming" / "Tencent" / "WeChat",
        ]

        def find_dll_in_tree(base_dir: Path) -> str | None:
            try:
                if not base_dir.exists():
                    return None
                # 限深搜索，避免全盘卡顿
                max_depth = 3
                queue = [(base_dir, 0)]
                while queue:
                    current_dir, depth = queue.pop(0)
                    try:
                        for child in current_dir.iterdir():
                            if child.is_file() and child.name in ("WeChatResource.dll", "Weixin.dll"):
                                return str(child)
                            if child.is_dir() and depth < max_depth:
                                queue.append((child, depth + 1))
                    except PermissionError:
                        continue
            except Exception:
                return None
            return None

        def resolve_shortcut_target(lnk_path: str) -> str | None:
            # 优先用快捷方式解析库，其次用系统脚本组件，失败则返回空值。
            try:
                import win32com.client  # 类型检查忽略：可选依赖
                shell = win32com.client.Dispatch("WScript.Shell")
                shortcut = shell.CreateShortcut(lnk_path)
                return shortcut.TargetPath
            except Exception:
                pass
            try:
                cmd = [
                    "powershell", "-NoProfile", "-Command",
                    f"(New-Object -COM WScript.Shell).CreateShortcut('{lnk_path}').TargetPath"
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
                if proc.returncode == 0:
                    target = proc.stdout.strip()
                    return target if target else None
            except Exception:
                pass
            return None

        def search_from_exe_folder(exe_path: str) -> str | None:
            try:
                exe = Path(exe_path)
                base = exe.parent
                if not base.exists():
                    return None
                # 先直接找同层
                direct_old = base / "WeChatResource.dll"
                direct_new = base / "Weixin.dll"
                if direct_old.exists():
                    return str(direct_old)
                if direct_new.exists():
                    return str(direct_new)
                # 再找形如 3.x 或 4.x 的子目录（版本号或方括号包裹版本）
                version_like = []
                for d in base.iterdir():
                    if d.is_dir():
                        name = d.name.strip()
                        if re.match(r"^\[?\d+(?:\.\d+){1,4}\]?$", name):
                            version_like.append(d)
                for d in version_like:
                    found = find_dll_in_tree(d)
                    if found:
                        return found
                # 最后兜底：向上一级再限深搜索
                return find_dll_in_tree(base)
            except Exception:
                return None

        found_dll_path: str | None = None

        # 1. 注册表（新版微信安装路径）
        try:
            import winreg  # 类型检查忽略：仅 Windows 可用
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Tencent\Weixin") as key:
                install_path, _ = winreg.QueryValueEx(key, "InstallPath")
                if install_path:
                    self.log_signal.emit("info", f"注册表路径: {install_path}")
                    found_dll_path = find_dll_in_tree(Path(install_path))
        except Exception:
            pass

        # 2) 常见安装目录限深搜索
        if not found_dll_path:
            for base in base_paths_to_check:
                found_dll_path = find_dll_in_tree(base)
                if found_dll_path:
                    break

        # 3. 桌面快捷方式解析（微信）
        if not found_dll_path:
            desktop_candidates = [
                user_home / "Desktop",
                Path(os.environ.get("Public", r"C:/Users/Public")) / "Desktop"
            ]
            lnk_paths: list[Path] = []
            for desk in desktop_candidates:
                try:
                    if desk.exists():
                        for p in desk.glob("*.lnk"):
                            name = p.name.lower()
                            if ("wechat" in name) or ("微信" in name):
                                lnk_paths.append(p)
                except Exception:
                    continue
            for lnk in lnk_paths:
                target = resolve_shortcut_target(str(lnk))
                if target and os.path.exists(target):
                    found_dll_path = search_from_exe_folder(target)
                    if found_dll_path:
                        break

        if found_dll_path:
            self.dll_path_entry.setText(found_dll_path)
            self.log_signal.emit("success", f"软件自启，自动检测微信资源文件成功")
            QMessageBox.information(self, "自动检测成功", f"已找到资源文件")
        else:
            self.log_signal.emit("warning", "未能自动检测到资源文件，请手动选择。")
            QMessageBox.warning(self, "自动检测失败", "未能在常用路径、注册表或桌面快捷方式定位到微信资源文件，请手动选择。\n提示：资源文件通常位于微信安装目录下版本号命名的子文件夹内。")


    def _browse_new_wav_file(self):
        self.log_signal.emit("info", "浏览新WAV文件...")
        initial_dir = os.path.dirname(self.dll_path) if self.dll_path else os.path.expanduser("~")
        filePath, _ = QFileDialog.getOpenFileName(self, "选择新的 .wav 提示音", initial_dir, "WAV 文件 (*.wav);;所有文件 (*)")
        if filePath:
            self.new_wav_path_entry.setText(filePath) 
            self.log_signal.emit("success", f"已选择新WAV文件: {filePath}")
        else:
            self.log_signal.emit("info", "未选择新WAV文件。")

    def _play_new_wav(self):
        self.log_signal.emit("info", f"准备播放新WAV: {self.new_wav_path}")
        if self.new_wav_path and os.path.exists(self.new_wav_path):
            self._start_play_sound_thread(self.new_wav_path)
        else:
            self.log_signal.emit("warning", "没有有效的新WAV文件可播放。")
            QMessageBox.warning(self, "播放失败", "请先选择一个有效的 .wav 文件。")

    def _start_play_sound_thread(self, file_path_to_play):
        self.log_signal.emit("info", f"开始播放声音: {os.path.basename(file_path_to_play)}")
        self.play_new_wav_button.setEnabled(False) 
        self.status_bar.showMessage(f"正在播放 {os.path.basename(file_path_to_play)}...")
        
        self.sound_player_thread = SoundPlayerThread(file_path_to_play, self)
        self.sound_player_thread.playback_finished.connect(self._on_sound_playback_finished)
        self.sound_player_thread.log_signal.connect(self.log_signal.emit)
        self.sound_player_thread.start()

    def _on_sound_playback_finished(self, file_played, success):
        if success:
            self.log_signal.emit("success", f"播放完成: {os.path.basename(file_played)}")
            self.status_bar.showMessage(f"播放完成: {os.path.basename(file_played)}", 3000)
        else:
            self.log_signal.emit("error", f"播放失败: {os.path.basename(file_played)}")
            self.status_bar.showMessage(f"播放失败: {os.path.basename(file_played)}", 3000)
        self.play_new_wav_button.setEnabled(True) 
        self._update_button_states() 

    # -------------------------------------------------------------------------
    # 日志输出、拖拽通用处理和在线铃声业务
    # -------------------------------------------------------------------------
    def _handle_log_message(self, level, message):
        if level.lower() == "info":
            return  # 不显示普通信息级别的日志
        timestamp = time.strftime("%H:%M:%S")
        # 使用富文本让日志框中不同日志级别显示不同颜色。
        level_color_map = {
            "error": "#D32F2F",  # 红色
            "warning": "#FFA000", # 橙色
            "success": "#388E3C", # 绿色
            "info": self.palette().color(QPalette.ColorRole.Text).name() # 使用调色板默认文本色
        }
        log_color = level_color_map.get(level.lower(), self.palette().color(QPalette.ColorRole.Text).name())

        formatted_message_html = f'<span style="color: {log_color};">[{timestamp}] [{level.upper()}] {message}</span>'
        
        self.log_text_edit.append(formatted_message_html) # 追加内容支持富文本
        self.log_text_edit.ensureCursorVisible() 

    def _base_drag_enter_event(self, event, expected_suffix_lower):
        if event.mimeData().hasUrls():
            url = event.mimeData().urls()[0]
            if url.isLocalFile():
                file_path = url.toLocalFile()
                if file_path.lower().endswith(expected_suffix_lower):
                    event.acceptProposedAction()
                    return True 
        event.ignore()
        return False 

    def _on_online_ringtone_downloaded(self, temp_file_path, original_title):
        self.status_bar.showMessage(f"'{original_title}' 已下载到临时位置", 5000)
        if temp_file_path and os.path.exists(temp_file_path):
            if hasattr(self, 'pending_apply_sound_target') and self.pending_apply_sound_target:
                self._set_sound_target_view("local", self.pending_apply_sound_target, trigger_fetch=False)
            reply = QMessageBox.question(self, "应用下载的铃声?",
                                         f"铃声 \"{original_title}\" 已成功下载。\n是否将其设置为当前要替换的新提示音文件?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                         QMessageBox.StandardButton.Yes)
            if reply == QMessageBox.StandardButton.Yes:
                self.new_wav_path_entry.setText(temp_file_path)
                self.log_signal.emit("success", f"在线铃声 '{original_title}' 已设置为替换文件: {temp_file_path}")
                self.tab_widget.setCurrentIndex(0)  # 切换到本地替换标签页
                # 用户确认后，弹出提示框
                title_msg = "设置成功"
                info_msg = f'''铃声 "{original_title}" 已成功设置为替换文件。

当前目标：{self._get_selected_sound_target_label()}
请在对应页面点击【执行替换】按钮以应用此铃声。'''
                QMessageBox.information(self, title_msg, info_msg)
            else:
                self.log_signal.emit("info", f"用户选择不立即应用下载的铃声 '{original_title}'. 文件位于: {temp_file_path}")
        else:
            self.log_signal.emit("error", f"下载的铃声 '{original_title}' 路径无效或文件不存在。")
        self.pending_apply_sound_target = None
        self._update_button_states()

    def _on_tab_changed(self, index):
        """当用户切换标签时触发"""
        print(f"切换到标签 #{index}")
        self.log_signal.emit("info", f"切换到标签 #{index}")
        
        # 切换到在线铃声总页时，按当前子页面自动加载数据。
        if index == 1:
            print("切换到在线铃声页面，自动加载数据...")
            self._refresh_button_clicked()  # 自动刷新

    def _fetch_online_ringtones(self, page=None):
        if page is None:
            page = self.current_online_page
        else:
            self.current_online_page = page

        sort_by_text = self.sort_by_combo.currentText()
        sort_order_text = self.sort_order_combo.currentText()
        sound_type = self._get_online_selected_sound_target()
        
        api_sort_by = self.current_sort_by_map.get(sort_by_text, "upload_date")
        api_sort_order = self.current_sort_order_map.get(sort_order_text, "desc")
        cache_key = (sound_type, page, api_sort_by, api_sort_order)
        self.last_online_fetch_key = cache_key

        cached_payload = self.online_ringtone_cache.get(cache_key)
        if cached_payload:
            self.status_bar.showMessage("已加载缓存的在线铃声列表。", 2000)
            self.online_ringtones_fetched_signal.emit(cached_payload[0], cached_payload[1])
            return

        self.status_bar.showMessage("正在获取在线铃声列表...")
        self.refresh_online_button.setEnabled(False)
        self.prev_page_button.setEnabled(False)
        self.next_page_button.setEnabled(False)

        self.online_fetch_worker = OnlineRingtoneFetchThread(page, api_sort_by, api_sort_order, sound_type, parent_app=self)
        self.online_fetch_worker.fetch_finished.connect(self.online_ringtones_fetched_signal.emit)
        self.online_fetch_worker.log_signal.connect(self.log_signal.emit)
        self.online_fetch_worker.start()

    def _clear_online_list_layout(self):
        while self.online_list_grid_layout.count():
            child = self.online_list_grid_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
            elif child.layout(): # 兼容意外加入的子布局
                # 规范清理子布局中的控件。
                while child.layout().count():
                    sub_child = child.layout().takeAt(0)
                    if sub_child.widget():
                        sub_child.widget().deleteLater()
                child.layout().deleteLater() 


    def _on_online_ringtones_fetched(self, ringtones, pagination_info):
        if self.last_online_fetch_key and not pagination_info.get('error'):
            self.online_ringtone_cache[self.last_online_fetch_key] = (ringtones, pagination_info.copy())
        self._clear_online_list_layout() # 清理上一轮列表项

        if not ringtones and pagination_info.get('error'):
            self.log_signal.emit("error", f"获取在线铃声失败: {pagination_info.get('error')}")
            error_label = QLabel(f"无法加载铃声: {pagination_info.get('error')}")
            error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            error_label.setStyleSheet("color: #00838F; font-size: 11pt; margin: 20px;") # 深蓝色错误文字
            self.online_list_grid_layout.addWidget(error_label, 0, 0, 1, 3) # 跨 3 列显示
        elif not ringtones:
            self.log_signal.emit("info", "没有找到在线铃声。")
            empty_label = QLabel("没有找到符合条件的在线铃声。")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_label.setStyleSheet("color: #00ACC1; font-size: 11pt; margin: 20px;") # 中蓝色文字
            self.online_list_grid_layout.addWidget(empty_label, 0, 0, 1, 3)
        else:
            self.log_signal.emit("success", f"成功获取 {len(ringtones)} 个在线铃声。")
            row = 0
            col = 0
            for ringtone in ringtones:
                title_label = QLabel(f"<b>{ringtone.get('title', 'N/A')}</b>")
                title_label.setWordWrap(True)
                title_label.setStyleSheet("font-size: 12pt; color: #006064; margin-top: 8px;") # 深蓝色标题

                sound_type_label_text = self.online_sound_type_map.get(ringtone.get('sound_type', 'notify'), "新消息通知")
                sound_type_label = QLabel(sound_type_label_text)
                sound_type_label.setStyleSheet("font-size: 9pt; color: #0f66d5; margin: 2px 0; font-weight: bold;")
                
                # 服务端现在会根据客户端的点赞状态自动调整点赞数。
                # 所以直接使用接口返回的点赞数字段即可。
                like_count_display = ringtone.get('like_count', 0)
                ringtone_id = ringtone.get('id')
                # 使用接口返回的客户端点赞模拟字段来确定点赞状态。
                client_simulated_like_active = ringtone.get('client_liked_simulated', False)

                meta_label_text = f"👤 上传者: {ringtone.get('uploader', 'N/A')} | 📥 下载: {ringtone.get('download_count', 0)} | ❤️ 点赞: {like_count_display}"
                meta_label = QLabel(meta_label_text)
                meta_label.setStyleSheet("font-size: 9pt; color: #00ACC1; margin: 3px 0;") # 中蓝色元数据
                meta_label.setObjectName(f"meta_label_{ringtone.get('id')}") # 设置对象名，便于后续更新

                desc_label = QLabel(ringtone.get('description', '')[:100] + ("..." if len(ringtone.get('description', '')) > 100 else ""))
                desc_label.setWordWrap(True)
                desc_label.setStyleSheet("font-size: 9pt; color: #0097A7; margin: 5px 0;") # 蓝色描述

                # 复制铃声数据，避免 lambda 中引用循环变量导致错乱。
                current_ringtone_data = ringtone.copy() 

                play_button = QPushButton("🔊 试听")
                play_button.setToolTip(f"试听 {current_ringtone_data.get('title', 'N/A')}")
                play_button.clicked.connect(lambda checked, r=current_ringtone_data: self._play_online_ringtone(r))
                play_button.setStyleSheet("font-size: 10pt;")

                apply_button = QPushButton("💾 应用")
                apply_button.setToolTip(f"下载并设置为替换铃声: {current_ringtone_data.get('title', 'N/A')}")
                apply_button.clicked.connect(lambda checked, r=current_ringtone_data: self._download_and_apply_online_ringtone(r))
                apply_button.setStyleSheet("font-size: 10pt;")
                
                like_button_text = f"{'❤️' if client_simulated_like_active else '🤍'} 赞 ({like_count_display})"
                like_button = QPushButton(like_button_text)
                like_button.setToolTip(f"为 {current_ringtone_data.get('title', 'N/A')} 点赞/取消点赞")
                like_button.setObjectName(f"like_button_{current_ringtone_data.get('id')}") 
                like_button.clicked.connect(lambda checked, r_id=current_ringtone_data.get('id'): self._like_online_ringtone(r_id))
                # 根据点赞状态设置不同风格
                if client_simulated_like_active:
                    like_button.setStyleSheet("font-size: 10pt; background-color: #E0F7FA; color: #00ACC1; font-weight: bold;")
                else:
                    like_button.setStyleSheet("font-size: 10pt; background-color: #E0F7FA;")

                item_layout = QVBoxLayout()
                item_layout.setContentsMargins(12, 10, 12, 10)
                item_layout.setSpacing(6)
                item_layout.addWidget(title_label)
                item_layout.addWidget(sound_type_label)
                item_layout.addWidget(meta_label)
                if ringtone.get('description'):
                    item_layout.addWidget(desc_label)
                
                actions_layout = QHBoxLayout()
                actions_layout.addWidget(play_button)
                actions_layout.addWidget(apply_button)
                actions_layout.addWidget(like_button)
                actions_layout.addStretch()
                item_layout.addLayout(actions_layout)

                # 每个铃声使用独立框架，增强视觉分隔。
                item_frame = QFrame()
                item_frame.setFrameShape(QFrame.Shape.StyledPanel) # 也可替换为另一种框架样式
                item_frame.setFrameShadow(QFrame.Shadow.Raised)
                item_frame.setLayout(item_layout)
                item_frame.setMinimumHeight(140) # 稍微增加高度
                item_frame.setMaximumHeight(220)
                item_frame.setObjectName("ringtone_item_frame") # 为样式选择器设置标识

                # 两列布局
                self.online_list_grid_layout.addWidget(item_frame, row, col)
                col += 1
                if col >= 2:
                    col = 0
                    row += 1
            
            # 列表数量不足时，用伸缩项把内容顶到上方。
            self.online_list_grid_layout.setRowStretch(row, 1)

        # 更新分页信息
        self.current_online_page = pagination_info.get('page', 1)
        self.total_online_pages = pagination_info.get('total_pages', 1)
        self.page_info_label.setText(f"页码: {self.current_online_page}/{self.total_online_pages}")
        self.page_info_label.setStyleSheet("font-size: 10pt; color: #006064; font-weight: bold;")
        self.prev_page_button.setEnabled(self.current_online_page > 1)
        self.next_page_button.setEnabled(self.current_online_page < self.total_online_pages)
        
        # 更新页码按钮样式
        if self.prev_page_button.isEnabled():
            self.prev_page_button.setStyleSheet("font-size: 10pt;")
        else:
            self.prev_page_button.setStyleSheet("font-size: 10pt; background-color: #E0F7FA; color: #B2EBF2;")
            
        if self.next_page_button.isEnabled():
            self.next_page_button.setStyleSheet("font-size: 10pt;")
        else:
            self.next_page_button.setStyleSheet("font-size: 10pt; background-color: #E0F7FA; color: #B2EBF2;")
        
        self.status_bar.showMessage("在线铃声列表已更新。", 3000)
        self.refresh_online_button.setEnabled(True)

    def _like_online_ringtone(self, ringtone_id):
        if not ringtone_id:
            self.log_signal.emit("warning", "无效的铃声ID，无法点赞。")
            return
        
        # 检查是否已经点过赞
        already_liked = is_ringtone_liked(ringtone_id)
        action = "取消点赞" if already_liked else "点赞"
        
        self.log_signal.emit("info", f"正在为铃声ID {ringtone_id} 发送{action}请求...")
        
        # 在这里添加调试信息
        print(f"发送{action}请求: ringtone_id={ringtone_id}, 当前状态: {'已点赞' if already_liked else '未点赞'}")
        
        self.like_worker = OnlineLikeRingtoneThread(ringtone_id, parent_app=self)
        self.like_worker.like_update_finished.connect(self.online_ringtone_like_updated_signal.emit)
        self.like_worker.log_signal.connect(self.log_signal.emit)
        self.like_worker.start()

    def _on_online_ringtone_like_updated(self, ringtone_id, new_like_count, is_liked):
        # 更新本地配置文件中的点赞记录
        if record_ringtone_like(ringtone_id, is_liked):
            action = "点赞" if is_liked else "取消点赞"
            self.log_signal.emit("success", f"铃声 {ringtone_id} {action}成功。")
        else:
            self.log_signal.emit("warning", f"铃声 {ringtone_id} 点赞状态更新，但本地记录保存失败")
        
        self.status_bar.showMessage(f"铃声 {ringtone_id} 点赞操作完成，正在刷新列表...", 3000)

        # 由于点赞数的显示逻辑现在完全由列表接口处理，
        # 我们需要刷新列表来获取正确的点赞数显示
        self._fetch_online_ringtones(page=self.current_online_page)

    def _play_online_ringtone(self, ringtone_data):
        file_url = ringtone_data.get('full_filepath')
        title = ringtone_data.get('title', '在线铃声')
        if not file_url:
            self.log_signal.emit("error", f"无法播放 '{title}': 文件URL无效。")
            QMessageBox.warning(self, "播放失败", f"铃声 '{title}' 的文件URL无效。")
            return
        
        self.log_signal.emit("info", f"准备播放在线铃声: {title} 从 {file_url}")
        # 在线文件需要先下载到临时位置，再用本地播放器试听。
        # 也可以引入可流式播放的库，但当前实现保持简单。
        self.status_bar.showMessage(f"正在下载并准备播放: {title}...")
        self.play_new_wav_button.setEnabled(False) # 临时禁用本地试听按钮

        # 复用通用下载线程获取临时试听文件。
        self.temp_download_worker = OnlineRingtoneDownloadThread(file_url, title, is_for_playback=True, parent_app=self)
        self.temp_download_worker.download_finished.connect(self._on_temp_ringtone_for_playback_downloaded)
        self.temp_download_worker.log_signal.connect(self.log_signal.emit)
        self.temp_download_worker.start()

    def _on_temp_ringtone_for_playback_downloaded(self, temp_file_path, original_title_or_url, success):
        self.play_new_wav_button.setEnabled(True) # 恢复本地试听按钮
        if success and temp_file_path:
            self.log_signal.emit("info", f"'{original_title_or_url}' 已下载到临时文件 '{temp_file_path}' 准备播放。")
            self._start_play_sound_thread(temp_file_path) # 播放下载好的临时文件
            # 可按需要在播放后或程序关闭时清理临时文件。
        else:
            self.log_signal.emit("error", f"下载临时播放文件 '{original_title_or_url}' 失败。")
            QMessageBox.critical(self, "播放失败", f"无法下载铃声 '{original_title_or_url}' 进行试听。")
            self.status_bar.showMessage("试听文件下载失败。", 3000)

    def _download_and_apply_online_ringtone(self, ringtone_data):
        file_url = ringtone_data.get('full_filepath')
        title = ringtone_data.get('title', '在线铃声')
        sound_type = ringtone_data.get('sound_type', 'notify')
        if not file_url:
            self.log_signal.emit("error", f"无法下载 '{title}': 文件URL无效。")
            QMessageBox.warning(self, "下载失败", f"铃声 '{title}' 的文件URL无效。")
            return

        self.log_signal.emit("info", f"开始下载应用铃声: {title} 从 {file_url}")
        self.status_bar.showMessage(f"正在下载 {title}...")
        self.pending_apply_sound_target = sound_type
        # 如后续需要，可在这里增加单项按钮禁用或全局下载锁。

        self.apply_download_worker = OnlineRingtoneDownloadThread(file_url, title, is_for_playback=False, parent_app=self)
        # 复用下载完成信号，由接收方决定后续处理。
        self.apply_download_worker.download_finished_for_apply.connect(self.online_ringtone_downloaded_signal.emit)
        self.apply_download_worker.log_signal.connect(self.log_signal.emit)
        self.apply_download_worker.start()

    def _refresh_button_clicked(self):
        """处理刷新按钮点击事件"""
        print("点击了刷新按钮，准备获取在线铃声...")
        self.log_signal.emit("info", "刷新在线铃声列表...")
        
        # 禁用刷新按钮防止重复点击
        self.refresh_online_button.setEnabled(False)
        
        # 显示加载状态
        self.status_bar.showMessage("正在加载在线铃声...")
        
        # 清空当前列表
        self._clear_online_list_layout()
        
        # 添加加载提示
        loading_label = QLabel("正在加载铃声列表...")
        loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.online_list_grid_layout.addWidget(loading_label, 0, 0)
        
        # 更新界面以显示加载标签
        QApplication.processEvents()
        
        try:
            # 重置为第一页
            self._fetch_online_ringtones(page=1)
        except Exception as e:
            # 处理任何可能的异常
            error_msg = f"刷新操作发生错误: {e}"
            self.log_signal.emit("error", error_msg)
            print(f"Error in _refresh_button_clicked: {error_msg}")
            
            # 移除加载标签
            if self.online_list_grid_layout.count() > 0:
                self._clear_online_list_layout()
            
            # 显示错误信息
            error_label = QLabel(f"加载失败: {error_msg}")
            error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.online_list_grid_layout.addWidget(error_label, 0, 0)
            
            # 重新启用刷新按钮
            self.refresh_online_button.setEnabled(True)


# ======================
# ====================== 后台线程基类区域 ======================
# ======================
# 所有耗时任务继承后台线程基类，通过信号把日志和结果发回主窗口，
# 避免网络请求、资源文件扫描、文件写入和音频播放阻塞界面主线程。
class BaseWorkerThread(QThread):
    log_signal = pyqtSignal(str, str) 

    def __init__(self, parent_app=None): 
        super().__init__()
        self.parent_app = parent_app

# ======================
# ====================== 传统资源文件提取/替换线程区域 ======================
# ======================
# 这两个线程包装上方的资源提取和资源替换核心函数。
class ExtractThread(BaseWorkerThread):
    extract_finished = pyqtSignal(object) 

    def __init__(self, dll_path, parent_app):
        super().__init__(parent_app)
        self.dll_path = dll_path

    def run(self):
        resource_info = extract_resource(self.dll_path, self.log_signal)
        self.extract_finished.emit(resource_info)

class ReplaceThread(BaseWorkerThread):
    replace_finished = pyqtSignal(bool) 

    def __init__(self, dll_path, resource_info, new_wav_path, parent_app):
        super().__init__(parent_app)
        self.dll_path = dll_path
        self.resource_info = resource_info
        self.new_wav_path = new_wav_path

    def run(self):
        success = replace_resource(self.dll_path, self.resource_info, self.new_wav_path, self.log_signal)
        self.replace_finished.emit(success)

# ======================
# ====================== 新版微信内嵌音频扫描与替换线程区域 ======================
# ======================
# 该区域按音频文件头和 Sound 序号定位新版微信内置声音。
# 替换时按当前 DLL 实际长度写入；过长截断、过短补零，源 WAV 文件不会被修改。
class WeixinScanThread(BaseWorkerThread):
    scan_finished = pyqtSignal(object)  # 发送目标声音条目字典

    def __init__(self, dll_path, parent_app=None):
        super().__init__(parent_app)
        self.dll_path = dll_path

    def run(self):
        sound_entries = {}
        try:
            with open(self.dll_path, "rb") as f:
                data = f.read()
            # 按音频文件头查找所有候选资源。
            pattern = re.compile(b"RIFF....WAVEfmt", re.DOTALL)
            matches = [m.start() for m in pattern.finditer(data)]
            # 与 BetterWX 保持一致：按 Sound 序号识别内置声音；长度使用当前 DLL 实际值。
            sound_names = {
                (0, 0x000110D0): "Lock",
                (1, 0x0001678C): "Notify",
                (2, 0x00022E2C): "Call Action",
                (3, 0x000857AE): "Call Ring",
                (4, 0x000126E0): "Unlock",
            }
            for i, idx in enumerate(matches):
                if idx < 4:
                    continue
                length = int.from_bytes(data[idx-4:idx], "big")
                if length <= 0 or idx + length > len(data):
                    self.log_signal.emit("warning", f"Sound {i} 长度异常: 0x{length:08X}")
                    continue

                target_key = WEIXIN_SOUND_INDEX_MAP.get(i)
                target_info = WEIXIN_SOUND_TARGETS.get(target_key) if target_key else None
                sound_name = target_info["name"] if target_info else sound_names.get((i, length), "")
                if sound_name:
                    self.log_signal.emit("info", f"Sound {i} 0x{length:08X} = {sound_name}")

                if target_info:
                    known_length = target_info.get("known_length", target_info.get("length"))
                    if known_length and length != known_length:
                        self.log_signal.emit("warning", f"{target_info['label']} 实际长度 0x{length:08X} 与已知值 0x{known_length:08X} 不同，将按实际长度处理。")
                    sound_entries[target_key] = {
                        "index": i,
                        "length": length,
                        "known_length": known_length,
                        "data_offset": idx,
                        "name": target_info["name"],
                        "label": target_info["label"],
                    }
        except Exception as e:
            self.log_signal.emit("error", f"新版微信资源文件 扫描错误: {e}")
        self.scan_finished.emit(sound_entries)

class WeixinReplaceThread(BaseWorkerThread):
    replace_finished = pyqtSignal(bool)

    def __init__(self, dll_path, sound_entry, new_wav_path, parent_app=None, sound_label="提示音"):
        super().__init__(parent_app)
        self.dll_path = dll_path
        self.sound_entry = sound_entry
        self.new_wav_path = new_wav_path
        self.sound_label = sound_label

    def run(self):
        try:
            with open(self.dll_path, "rb") as f:
                data = bytearray(f.read())

            idx = self.sound_entry["data_offset"]
            length_offset = idx - 4
            wav_length = int.from_bytes(data[length_offset:length_offset + 4], "big")

            if not os.path.exists(self.new_wav_path):
                self.log_signal.emit("error", f"WAV 不存在: {self.new_wav_path}")
                self.replace_finished.emit(False)
                return

            with open(self.new_wav_path, "rb") as wf:
                wav_data = wf.read()

            wav_info = parse_wav_info(wav_data)
            if not wav_info["ok"]:
                self.log_signal.emit("error", f"无效的WAV文件头：{wav_info['error']}")
                self.replace_finished.emit(False)
                return

            try:
                pcm16, changes = convert_wav_to_wechat_pcm(wav_data, wav_info)
            except ValueError as exc:
                self.log_signal.emit("error", f"WAV 无法转换为微信支持的格式：{exc}")
                self.replace_finished.emit(False)
                return

            if changes:
                self.log_signal.emit("info", "已将 WAV 转换为微信支持的格式：" + "；".join(changes))

            if wav_length < 44:
                self.log_signal.emit("error", f"{self.sound_label} 槽位长度异常: 0x{wav_length:X}")
                self.replace_finished.emit(False)
                return

            # 微信按固定的 44 字节头 + 44100Hz 16 位双声道 PCM 解码，头长度和采样率都不能变。
            max_pcm = (wav_length - 44) // 4 * 4
            if len(pcm16) > max_pcm:
                self.log_signal.emit("warning", f"{self.sound_label} WAV文件过长: 0x{44 + len(pcm16):X} > 0x{wav_length:X}，将按 BetterWX 逻辑截断写入。")
                pcm16 = pcm16[:max_pcm]
            elif len(pcm16) < max_pcm:
                pad_count = wav_length - 44 - len(pcm16)
                self.log_signal.emit("warning", f"{self.sound_label} WAV文件过短: 0x{44 + len(pcm16):X} < 0x{wav_length:X}，将按 BetterWX 逻辑补 0x{pad_count:X} 字节写入。")

            wav_data = build_wechat_wav_header(len(pcm16)) + pcm16
            if len(wav_data) < wav_length:
                wav_data += b"\x00" * (wav_length - len(wav_data))

            # 创建备份
            bak = self.dll_path + ".bak"
            if not os.path.exists(bak):
                try:
                    shutil.copy2(self.dll_path, bak)
                except PermissionError:
                    self.log_signal.emit("error", "创建备份失败，请以管理员身份运行")
                    self.replace_finished.emit(False)
                    return

            data[idx:idx + wav_length] = wav_data
            try:
                with open(self.dll_path, "wb") as f:
                    f.write(data)
            except PermissionError:
                self.log_signal.emit("error", "写入失败，文件被占用或权限不足")
                self.replace_finished.emit(False)
                return

            self.log_signal.emit("success", f"{self.sound_label} 已写入（微信标准 44100Hz / 16 位 / 双声道 PCM WAV）。")
            self.replace_finished.emit(True)
        except Exception as e:
            self.log_signal.emit("error", f"替换失败: {e}")
            self.replace_finished.emit(False)

# ======================
# ====================== 本地音频试听线程区域 ======================
# ======================
# 系统环境下使用音频模块播放音频，播放完成后通知界面恢复状态。
class SoundPlayerThread(BaseWorkerThread):
    playback_finished = pyqtSignal(str, bool) 

    def __init__(self, file_path, parent_app):
        super().__init__(parent_app)
        self.file_path = file_path
    
    def run(self):
        played_successfully = False
        error_message = "Unknown playback error"

        if platform.system() == "Windows":
            try:
                import winsound
                winsound.PlaySound(self.file_path, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
                played_successfully = True
                self.log_signal.emit("info", f"winsound 播放完成: {os.path.basename(self.file_path)}")
            except Exception as e_winsound:
                error_message = f"winsound 错误: {e_winsound}"
                self.log_signal.emit("error", error_message)
        
        if not played_successfully:
            # 系统音频模块不可用时记录最后一次错误；如需跨平台播放，可后续接入音频库。
            if error_message == "Unknown playback error": # 系统音频模块未执行时使用通用错误信息
                 error_message = "没有可用的音频播放方法。仅在Windows上支持winsound。"
            self.log_signal.emit("error", f"播放失败: {error_message}")
        
        self.playback_finished.emit(self.file_path, played_successfully)

# ======================
# ====================== 在线铃声列表获取线程区域 ======================
# ======================
# 远端接口固定地址区域：在线铃声列表接口。
# 线程会把本地点赞状态一起提交给服务端，用于生成当前客户端的显示状态。
class OnlineRingtoneFetchThread(BaseWorkerThread):
    fetch_finished = pyqtSignal(list, dict) # 发送铃声列表和分页/错误信息

    def __init__(self, page, sort_by, sort_order, sound_type="notify", parent_app=None):
        super().__init__(parent_app)
        self.page = page
        self.sort_by = sort_by
        self.sort_order = sort_order
        self.sound_type = sound_type
        self.api_url = ONLINE_RINGTONES_LIST_API_URL
    
    def _get_liked_ringtones_list(self):
        """获取当前所有已点赞的铃声ID列表"""
        liked_ringtones = []
        try:
            config = configparser.ConfigParser()
            if os.path.exists(CONFIG_FILE):
                config.read(CONFIG_FILE, encoding='utf-8')
                if config.has_section(LIKED_RINGTONES_SECTION):
                    # 获取所有已点赞的铃声ID
                    for ringtone_id in config.options(LIKED_RINGTONES_SECTION):
                        try:
                            liked_ringtones.append(int(ringtone_id))
                        except ValueError:
                            continue  # 跳过无效的ID
        except Exception as e:
            print(f"获取点赞列表时出错: {e}")
        
        return liked_ringtones

    def run(self):
        ringtones = []
        pagination_info = {}
        try:
            # 获取当前所有已点赞的铃声ID列表
            liked_ringtones = self._get_liked_ringtones_list()
            
            params = {
                'page': self.page,
                'limit': 10, # 客户端网格每页显示数量
                'sort': self.sort_by,
                'order': self.sort_order,
                'sound_type': self.sound_type,
            }
            
            # 准备提交数据，包含客户端的点赞状态
            post_data = {
                'client_type': 'python',
                'python_liked_ringtones': json.dumps(liked_ringtones)  # 发送结构化文本格式的点赞列表
            }
            
            self.log_signal.emit("info", f"正在从 {self.api_url} 获取在线铃声，参数: {params}")
            
            # 添加调试输出
            print(f"请求在线铃声列表: URL={self.api_url}, GET参数={params}, POST数据={post_data}")
            
            # 使用会话对象，同时发送查询参数和提交参数
            session = requests.Session()
            response = session.post(self.api_url, params=params, data=post_data, timeout=15)
            response.raise_for_status()
            
            # 输出原始响应以便调试
            print(f"接口响应状态码: {response.status_code}")
            print(f"接口响应内容: {response.text[:500]}...") # 只打印前500个字符，避免日志过长
            
            data = response.json()
            ringtones = data.get('ringtones', [])
            pagination_info = {
                'page': data.get('page', self.page),
                'total_pages': data.get('total_pages', 1),
                'total_ringtones': data.get('total_ringtones', 0)
            }
            self.log_signal.emit("info", f"收到 {len(ringtones)} 个铃声。分页信息: {pagination_info}")

        except requests.exceptions.Timeout:
            error_msg = "获取在线铃声超时。"
            self.log_signal.emit("error", error_msg)
            pagination_info['error'] = error_msg
            print(f"Error: {error_msg}")
        except requests.exceptions.ConnectionError as ce:
            error_msg = f"无法连接到在线铃声服务器: {ce}"
            self.log_signal.emit("error", error_msg)
            pagination_info['error'] = error_msg
            print(f"Error: {error_msg}")
        except requests.exceptions.RequestException as e:
            error_msg = f"获取在线铃声失败: {e}"
            self.log_signal.emit("error", error_msg)
            pagination_info['error'] = error_msg
            print(f"Error: {error_msg}")
        except ValueError as e: # 结构化数据解析错误
            error_msg = f"解析在线铃声数据失败: {e}"
            self.log_signal.emit("error", error_msg)
            pagination_info['error'] = error_msg
            print(f"Error: {error_msg}")
            # 如果是结构化数据解析错误，尝试打印原始响应。
            try:
                if 'response' in locals():
                    print(f"无法解析的原始响应: {response.text}")
            except:
                pass
        except Exception as ex:
            error_msg = f"未知错误: {ex}"
            self.log_signal.emit("error", error_msg)
            pagination_info['error'] = error_msg
            print(f"Error: {error_msg}")
        finally:
            # 总是确保发送结果，即使是空列表
            print(f"向UI发送 {len(ringtones)} 个铃声和分页信息")
            self.fetch_finished.emit(ringtones, pagination_info)

# ======================
# ====================== 在线铃声下载线程区域 ======================
# ======================
# 下载的音频先保存到临时下载目录，随后可用于试听或应用到本地微信资源。
class OnlineRingtoneDownloadThread(BaseWorkerThread):
    download_finished = pyqtSignal(str, str, bool) # 临时文件路径、原始标题或地址、是否成功，用于试听
    download_finished_for_apply = pyqtSignal(str, str) # 临时文件路径、原始标题，用于应用

    def __init__(self, file_url, original_title, is_for_playback=False, parent_app=None):
        super().__init__(parent_app)
        self.file_url = file_url
        self.original_title = original_title
        self.is_for_playback = is_for_playback

    @staticmethod
    def _is_valid_wav_file(file_path):
        try:
            with open(file_path, "rb") as f:
                head = f.read(12)
            return len(head) == 12 and head[:4] == b"RIFF" and head[8:12] == b"WAVE"
        except OSError:
            return False

    def run(self):
        temp_file_path = ""
        success = False
        part_file_path = ""
        try:
            # 创建临时文件保存下载的音频。
            # 为了便于用户查看，临时文件保存到程序目录下的临时下载目录。
            temp_save_dir = os.path.join(get_app_dir(), "temp_downloads")
            if not os.path.exists(temp_save_dir):
                os.makedirs(temp_save_dir, exist_ok=True)
            
            # 清理标题中的非法字符，用作临时文件名的一部分。
            safe_filename_base = "".join(c if c.isalnum() or c in (' ','-','_') else '_' for c in self.original_title)
            safe_filename_base = safe_filename_base.replace(' ', '_')[:50] # 限制文件名长度
            # 用下载地址的哈希做文件名后缀：同一个铃声不管试听多少次、试听还是应用，
            # 都落在同一个文件上，已经下载过就直接复用，不再重复下载。
            url_digest = hashlib.sha1(self.file_url.encode("utf-8")).hexdigest()[:10]
            temp_filename = f"temp_{safe_filename_base}_{url_digest}.wav"
            temp_file_path = os.path.join(temp_save_dir, temp_filename)

            if os.path.exists(temp_file_path) and self._is_valid_wav_file(temp_file_path):
                self.log_signal.emit("info", f"'{self.original_title}' 已下载过，直接复用：{temp_file_path}")
                success = True
            else:
                self.log_signal.emit("info", f"正在从 {self.file_url} 下载铃声 '{self.original_title}'")
                response = requests.get(self.file_url, stream=True, timeout=20)
                response.raise_for_status()

                # 先写 .part 临时文件，校验通过后再原子改名，避免留下半截文件被当成缓存复用。
                part_file_path = temp_file_path + ".part"
                with open(part_file_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)

                if not self._is_valid_wav_file(part_file_path):
                    raise ValueError("下载到的内容不是有效的 WAV 文件")

                os.replace(part_file_path, temp_file_path)
                part_file_path = ""
                self.log_signal.emit("success", f"'{self.original_title}' 已下载到 {temp_file_path}")
                success = True

        except requests.exceptions.RequestException as e:
            self.log_signal.emit("error", f"从 {self.file_url} 下载 '{self.original_title}' 失败: {e}")
        except ValueError as e:
            self.log_signal.emit("error", f"下载 '{self.original_title}' 的内容无效: {e}")
        except IOError as e:
            self.log_signal.emit("error", f"写入 '{self.original_title}' 的临时文件失败: {e}")
        except Exception as e:
            self.log_signal.emit("error", f"下载 '{self.original_title}' 时发生未知错误: {e}")
        finally:
            if part_file_path and os.path.exists(part_file_path):
                try:
                    os.remove(part_file_path)
                except OSError:
                    pass

        if self.is_for_playback:
            self.download_finished.emit(temp_file_path if success else "", self.original_title, success)
        else: # 用于应用铃声
            if success:
                self.download_finished_for_apply.emit(temp_file_path, self.original_title)
            else: # 应用场景失败时也发送空路径，便于界面处理
                self.download_finished_for_apply.emit("", self.original_title) 

# ======================
# ====================== 在线铃声点赞线程区域 ======================
# ======================
# 远端接口固定地址区域：点赞/取消点赞接口。
# 即使远端请求失败，也会回退到本地点赞状态切换，保证界面可继续响应。
class OnlineLikeRingtoneThread(BaseWorkerThread):
    like_update_finished = pyqtSignal(int, int, bool) # 铃声ID、最新点赞数、当前用户是否已点赞

    def __init__(self, ringtone_id, parent_app=None):
        super().__init__(parent_app)
        self.ringtone_id = ringtone_id
        self.api_url = ONLINE_RINGTONE_LIKE_API_URL
        print(f"初始化点赞线程，ID={ringtone_id}，API路径={self.api_url}")

    def run(self):
        new_like_count = 0
        is_liked_by_user = False
        
        # 获取当前本地点赞状态
        current_liked_status = is_ringtone_liked(self.ringtone_id)
        target_liked_status = not current_liked_status  # 切换状态
        
        try:
            action = "取消点赞" if current_liked_status else "点赞"
            self.log_signal.emit("info", f"发送{action}请求 ID={self.ringtone_id}")
            
            # 准备请求参数
            params = {
                'ringtone_id': self.ringtone_id,
                'client_type': 'python'  # 标识这是来自本程序客户端的请求
            }
            
            # 添加调试输出
            print(f"请求参数: {params}")
            print(f"接口地址: {self.api_url}")
            print(f"当前状态: {'已点赞' if current_liked_status else '未点赞'} -> 目标状态: {'已点赞' if target_liked_status else '未点赞'}")
            
            # 发送请求
            try:
                response = requests.post(self.api_url, data=params, timeout=15)
                
                # 输出完整响应内容进行调试
                print(f"接口响应状态码: {response.status_code}")
                print(f"接口响应内容: {response.text}")
                
                if response.status_code == 200:
                    try:
                        data = response.json()
                        if data.get('success'):
                            # 对于本程序客户端，接口返回真实的数据库点赞数，不会实际修改数据库。
                            real_like_count = data.get('like_count', 0)
                            is_liked_by_user = target_liked_status  # 使用我们计算的目标状态
                            
                            # 点赞数的显示逻辑完全由列表接口处理，这里不需要再加一。
                            # 下次刷新列表时，列表接口会根据新的点赞状态自动调整显示。
                            new_like_count = real_like_count  # 直接使用接口返回的真实数量
                            
                            action_result = "点赞" if is_liked_by_user else "取消点赞"
                            self.log_signal.emit("success", f"{action_result}成功！当前真实点赞数: {new_like_count}")
                            
                            # 更新本地点赞状态记录
                            record_ringtone_like(self.ringtone_id, is_liked_by_user)
                        else:
                            error_msg = data.get('message', '未知错误')
                            self.log_signal.emit("warning", f"接口报告错误: {error_msg}，使用本地状态切换")
                            # 使用本地状态切换
                            new_like_count = data.get('like_count', 0)  # 尝试获取返回的点赞数
                            is_liked_by_user = target_liked_status
                            
                            # 更新本地点赞状态记录
                            record_ringtone_like(self.ringtone_id, is_liked_by_user)
                    except ValueError as e:
                        self.log_signal.emit("warning", f"解析API响应失败: {e}，使用本地状态切换")
                        # 使用本地状态切换
                        new_like_count = 0
                        is_liked_by_user = target_liked_status
                        
                        # 更新本地点赞状态记录
                        record_ringtone_like(self.ringtone_id, is_liked_by_user)
                else:
                    self.log_signal.emit("warning", f"接口响应状态码异常: {response.status_code}，使用本地状态切换")
                    new_like_count = 0
                    is_liked_by_user = target_liked_status
                    
                    # 更新本地点赞状态记录
                    record_ringtone_like(self.ringtone_id, is_liked_by_user)
            
            except requests.RequestException as e:
                # 请求异常处理
                self.log_signal.emit("warning", f"API请求异常: {e}，使用本地状态切换")
                print(f"点赞请求异常: {e}")
                # 使用本地状态切换
                new_like_count = 0
                is_liked_by_user = target_liked_status
                
                # 更新本地点赞状态记录
                record_ringtone_like(self.ringtone_id, is_liked_by_user)
        
        except Exception as e:
            print(f"点赞过程中发生未处理异常: {e}")
            self.log_signal.emit("error", f"点赞请求失败: {e}，使用本地状态切换")
            # 使用本地状态切换
            new_like_count = 0
            is_liked_by_user = target_liked_status
            
            # 更新本地点赞状态记录
            record_ringtone_like(self.ringtone_id, is_liked_by_user)
        
        # 无论如何都发送信号让界面更新。
        print(f"发送点赞结果: ID={self.ringtone_id}, 点赞数={new_like_count}, 已点赞={is_liked_by_user}")
        self.like_update_finished.emit(self.ringtone_id, new_like_count, is_liked_by_user)

# ======================
# ====================== 主函数 (PyQt) ======================
# ======================
def main():
    if platform.system() == "Windows":
        try:
            is_admin = ctypes.windll.shell32.IsUserAnAdmin()
        except Exception as e:
            print(f"无法检查管理员权限: {e}. 继续运行，但某些操作可能失败。")
            is_admin = False # 检查失败时按非管理员处理

        if not is_admin:
            print("尝试以管理员权限重新启动...")
            try:
                # 拼接解释器启动参数，自动处理路径中的空格和引号。
                script_and_args = subprocess.list2cmdline(sys.argv)

                ret = ctypes.windll.shell32.ShellExecuteW(
                    None,         # 窗口句柄
                    "runas",      # 以管理员权限运行
                    sys.executable, # 当前解释器
                    script_and_args,  # 脚本和命令行参数
                    None,         # 工作目录
                    1             # 正常显示窗口
                )

                if ret > 32:
                    print("管理员权限请求已发送，当前程序将退出。")
                    sys.exit(0) # 退出当前非管理员实例
                else:
                    print(f"管理员权限请求失败，错误码: {ret}。")
                    # 如果还没有应用实例，则临时创建一个用于显示错误弹窗。
                    error_app = QApplication.instance() 
                    if not error_app:
                        error_app = QApplication(sys.argv)
                    QMessageBox.critical(None, "权限错误", 
                                         f"无法获取管理员权限 (错误码: {ret})。\n请手动以管理员身份运行本程序。")
                    sys.exit(1) # 提权失败时退出
            except Exception as e_elevate:
                print(f"提升权限时发生错误: {e_elevate}")
                error_app = QApplication.instance()
                if not error_app:
                    error_app = QApplication(sys.argv)
                QMessageBox.critical(None, "错误", 
                                     f"尝试提升权限时出错: {e_elevate}。\n请手动以管理员身份运行。")
                sys.exit(1)

    # 继续启动应用。
    # 应用实例是单例；如果已存在则复用。
    app = QApplication.instance() 
    if not app: 
        app = QApplication(sys.argv)

    app.setApplicationName("WeChatSoundChanger")
    app.setApplicationVersion(APP_VERSION)
    
    # 执行更新检查，传入应用实例便于弹窗和事件循环使用。
    if not handle_update_check(app): 
        sys.exit(1) # 更新检查要求终止时退出
    
    if not os.path.exists("logo.png"):
        print("注意: logo.png 未在程序目录中找到。程序图标和部分界面Logo可能不会显示。")

    main_window = WeChatSoundEditorPyQtApp() # 主窗口会使用当前应用实例
    main_window.show()
    sys.exit(app.exec())


# ======================
# ====================== 更新检查函数 ======================
# ======================
def handle_update_check(app_instance):
    """
    检查应用更新。如果需要更新或检查失败，则提示用户并可能退出。
    返回 True 如果可以继续运行程序, False 如果应该退出。
    app_instance：QApplication 实例，用于 QMessageBox 和界面状态处理。
    """
# 远端接口固定地址区域：版本更新检查接口。
    # 当前版本号来自上方版本号变量，服务端返回是否强制用户前往下载新版本。
    update_check_url = UPDATE_CHECK_API_URL
    
    current_version = APP_VERSION
    print(f"当前版本: {current_version}. 正在检查更新从: {update_check_url}")
    
    # 确定消息框的父窗口，并尽量找到可显示状态栏消息的窗口。
    # 如果传入对象是主窗口，可以直接使用它；否则尝试使用当前活动窗口。
    widget_parent_for_dialog = None
    status_bar_owner = None
    if isinstance(app_instance, WeChatSoundEditorPyQtApp):
        widget_parent_for_dialog = app_instance
        status_bar_owner = app_instance
    elif isinstance(app_instance, QApplication) and QApplication.activeWindow():
        # 传入对象只是应用实例时，尝试使用当前活动窗口。
        # 这适用于主窗口尚未完全创建但应用实例已存在的场景。
        active_win = QApplication.activeWindow()
        if isinstance(active_win, QWidget): # 确认活动窗口是界面控件
             widget_parent_for_dialog = active_win
        # 如果活动窗口正好是主窗口，则也能更新状态栏。
        if isinstance(active_win, WeChatSoundEditorPyQtApp):
            status_bar_owner = active_win
            
    if status_bar_owner and hasattr(status_bar_owner, 'status_bar') and hasattr(status_bar_owner.status_bar, 'showMessage'):
        status_bar_owner.status_bar.showMessage(f"正在检查更新（v{current_version})...")

    try:
        response = requests.get(update_check_url, params={"version": current_version}, timeout=10) 
        response.raise_for_status() 
        
        update_data = response.json()
        print(f"API 响应: {update_data}")

        if not isinstance(update_data, dict) or not update_data.get("success"):
            error_message_from_api = update_data.get("message", "API未报告成功或返回数据格式无效。")
            QMessageBox.critical(widget_parent_for_dialog,
                                 "更新检查失败",
                                 f"从服务器收到的更新数据格式无效或API报告错误: {error_message_from_api}\n请联系管理员。程序将退出。")
            return False

        version_info = update_data.get("version")
        if not isinstance(version_info, dict):
            QMessageBox.critical(widget_parent_for_dialog,
                                 "更新数据错误",
                                 f"服务器返回的版本信息格式无效。\n请联系管理员。程序将退出。")
            return False

        update_required = version_info.get("update_required", False)
        latest_version = version_info.get("latest_version", "N/A")
        notes = version_info.get("release_notes", "无详细信息。")
        download_url = version_info.get("download_url", "")

        if update_required:
            msg_box = QMessageBox(widget_parent_for_dialog)
            msg_box.setIcon(QMessageBox.Icon.Information)
            msg_box.setWindowTitle("发现新版本！")
            msg_box.setText(f"检测到新版本: <b>{latest_version}</b> (您当前为: {current_version})。<br><br>"
                            f"<b>更新内容:</b><br><pre>{notes}</pre><br>"
                            f"是否立即前往下载页面更新？")
            
            update_button = msg_box.addButton("立即更新", QMessageBox.ButtonRole.YesRole)
            exit_button = msg_box.addButton("退出程序", QMessageBox.ButtonRole.NoRole)
            msg_box.setDefaultButton(update_button)
            
            msg_box.exec()

            clicked_button = msg_box.clickedButton()
            if clicked_button == update_button:
                if download_url:
                    print(f"正在打开下载链接: {download_url}")
                    webbrowser.open(download_url)
                else:
                    QMessageBox.warning(widget_parent_for_dialog, 
                                        "无下载链接", "抱歉，未提供新版本的下载链接。")
                return False # 退出程序，让用户执行更新
            else: # 点击退出或关闭弹窗
                return False # 用户选择退出
        else:
            print("当前已是最新版本。")
            if status_bar_owner and hasattr(status_bar_owner, 'status_bar') and hasattr(status_bar_owner.status_bar, 'showMessage'):
                status_bar_owner.status_bar.showMessage("当前已是最新版本。", 3000)
            return True # 继续运行

    except requests.exceptions.Timeout:
        QMessageBox.warning(widget_parent_for_dialog, 
                             "更新检查超时",
                             f"连接更新服务器超时（超过10秒）。\n请检查您的网络连接或稍后再试。程序将继续运行，但您可能错过更新。")
        return True # 警告后继续运行
    except requests.exceptions.ConnectionError:
        QMessageBox.warning(widget_parent_for_dialog, 
                             "网络连接错误",
                             f"无法连接到更新服务器({update_check_url})。\n请检查您的网络连接和服务器地址是否正确。程序将继续运行，但您可能错过更新。")
        return True # 警告后继续运行
    except requests.exceptions.RequestException as e:
        QMessageBox.warning(widget_parent_for_dialog, 
                             "更新检查失败",
                             f"检查更新时发生错误: {e}\n程序将继续运行，但您可能错过更新。")
        return True # 警告后继续运行
    except ValueError as e: # 结构化数据解析错误
        QMessageBox.warning(widget_parent_for_dialog, 
                             "更新数据错误",
                             f"无法解析从服务器返回的更新信息: {e}\n请联系管理员。程序将继续运行，但您可能错过更新。")
        return True # 警告后继续运行
    except Exception as ex: # 捕获其他未预期错误
        QMessageBox.warning(widget_parent_for_dialog, 
                             "未知更新错误",
                             f"检查更新时发生未知错误: {ex}\n程序将继续运行，但您可能错过更新。")
        return True # 默认继续运行
    return True # 兜底返回 True，避免异常分支阻止程序启动


# ======================
# ====================== 程序入口 ======================
# ======================
if __name__ == "__main__":
    main()
