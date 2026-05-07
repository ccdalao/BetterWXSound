<div align="center">

<svg width="920" height="260" viewBox="0 0 920 260" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="920" y2="260" gradientUnits="userSpaceOnUse">
      <stop stop-color="#0F6CBD"/>
      <stop offset="0.48" stop-color="#5B5FC7"/>
      <stop offset="1" stop-color="#107C10"/>
    </linearGradient>
    <linearGradient id="shine" x1="0" y1="0" x2="920" y2="0" gradientUnits="userSpaceOnUse">
      <stop stop-color="white" stop-opacity="0"/>
      <stop offset="0.5" stop-color="white" stop-opacity="0.22"/>
      <stop offset="1" stop-color="white" stop-opacity="0"/>
    </linearGradient>
    <filter id="shadow" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="16" stdDeviation="18" flood-color="#001423" flood-opacity="0.28"/>
    </filter>
  </defs>
  <rect width="920" height="260" rx="28" fill="url(#bg)"/>
  <path d="M-20 210 C180 110 260 310 460 170 C640 45 720 140 950 55" stroke="url(#shine)" stroke-width="44" stroke-linecap="round"/>
  <g filter="url(#shadow)">
    <rect x="54" y="48" width="812" height="164" rx="22" fill="white" fill-opacity="0.12" stroke="white" stroke-opacity="0.25"/>
  </g>
  <circle cx="128" cy="130" r="48" fill="white" fill-opacity="0.16"/>
  <path d="M106 130 C106 116 117 105 131 105 H142 C151 105 158 112 158 121 V139 C158 148 151 155 142 155 H131 C117 155 106 144 106 130Z" fill="white"/>
  <path d="M165 114 C176 124 176 136 165 146" stroke="white" stroke-width="8" stroke-linecap="round"/>
  <path d="M181 99 C202 119 202 141 181 161" stroke="white" stroke-width="8" stroke-linecap="round" opacity="0.72"/>
  <text x="214" y="106" fill="white" font-size="38" font-family="Segoe UI, Microsoft YaHei, Arial" font-weight="700">WeChat Sound Changer</text>
  <text x="214" y="148" fill="white" fill-opacity="0.9" font-size="20" font-family="Segoe UI, Microsoft YaHei, Arial">微信提示音修改工具 · PyQt6 Fluent UI</text>
  <text x="214" y="184" fill="white" fill-opacity="0.76" font-size="15" font-family="Segoe UI, Microsoft YaHei, Arial">支持新消息通知与微信 4.x 通话来电铃声替换，兼容 BetterWX 的 WAV 定位逻辑</text>
</svg>

<br/>

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PyQt6](https://img.shields.io/badge/PyQt6-Fluent-41CD52?style=for-the-badge&logo=qt&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=for-the-badge&logo=windows11&logoColor=white)
![License](https://img.shields.io/badge/Freeware-Do%20Not%20Resell-FFB900?style=for-the-badge)

</div>

## 项目简介

`WeChatSoundChanger` 是一个 Windows 桌面工具，用于替换电脑微信内置提示音。新版客户端使用 `PyQt6 + qfluentwidgets` 重构，保留原有业务逻辑，并增加微信 4.x 通话来电铃声支持。

> 操作前请关闭微信，并以管理员权限运行程序。

## 功能亮点

| 模块 | 能力 |
| --- | --- |
| 本地替换 | 选择微信资源文件和 WAV 文件，执行新消息通知或来电铃声替换 |
| 微信 3.x | 支持传统资源文件中的新消息通知音 |
| 微信 4.x | 按 Sound 序号扫描 `Weixin.dll`，支持 Sound 1 与 Sound 3 |
| 在线铃声 | 新消息通知与通话来电铃声分组列表、试听、下载、点赞 |
| 默认恢复 | `default_sounds/Default.wav` 与 `default_sounds/Default_Call_Ring.wav` 统一管理 |
| 运行状态 | 检测微信是否关闭、资源文件是否占用、当前是否管理员权限 |

## 声音规则

| 声音 | Sound 序号 | 说明 |
| --- | ---: | --- |
| 新消息通知 | Sound 1 | 当前版本通常为 `0x0001678C`，主程序按扫描到的实际长度处理 |
| 通话来电铃声 | Sound 3 | 不死认固定长度，不同微信 4.x 小版本可能不同 |

替换逻辑与 BetterWX 保持一致：

- WAV 过长：写入时截断到当前 DLL 的实际声音长度
- WAV 过短：写入时补 `0x00`
- 用户选择的源 WAV 文件不会被修改

## 目录结构

```text
WE_2/
├─ tttt_fluent.py              # 新版 PyQt6 Fluent UI 入口
├─ tttt.py                     # 旧版业务逻辑母本，仍被新版客户端复用
├─ extract_call_ring.py        # 从 Weixin.dll 提取默认来电铃声的小工具
├─ default_sounds/
│  ├─ Default.wav              # 默认新消息通知音
│  └─ Default_Call_Ring.wav    # 默认通话来电铃声
├─ web/                        # 在线铃声网站与接口代码
├─ logo.png
├─ logo.ico
├─ config.ini
└─ 打包指令.md
```

## 运行源码

```powershell
python311 -m pip install PyQt6 PyQt6-Fluent-Widgets requests pywin32
python311 .\tttt_fluent.py
```

## 提取默认来电铃声

把 `Weixin.dll` 放到项目根目录后执行：

```powershell
python311 .\extract_call_ring.py
```

输出：

```text
default_sounds\Default_Call_Ring.wav
```

## 打包发布

推荐目录版发布，不建议单文件 exe。

```powershell
python311 -m PyInstaller `
  --noconfirm `
  --clean `
  --onedir `
  --windowed `
  --noupx `
  --name WeChatSoundChanger `
  --icon ".\logo.ico" `
  --contents-directory "_internal" `
  --add-data ".\Default.wav;." `
  --add-data ".\logo.png;." `
  --add-data ".\logo.ico;." `
  --collect-data qfluentwidgets `
  --exclude-module torch `
  --exclude-module torchvision `
  --exclude-module scipy `
  --exclude-module numpy `
  --exclude-module pandas `
  --exclude-module matplotlib `
  ".\tttt_fluent.py"
```

发布目录建议：

```text
dist/WeChatSoundChanger/
├─ WeChatSoundChanger.exe
├─ config.ini
├─ cache/
├─ temp_downloads/
├─ default_sounds/
└─ _internal/
```

## 注意事项

- 请完全退出微信后再替换。
- 推荐右键 `WeChatSoundChanger.exe`，选择“以管理员身份运行”。
- 微信 3.x 不支持通话来电铃声替换。
- 在线铃声接口依赖 `blog.ercer.cn` 域名解析和服务器可用性。
- 本工具为免费软件，请勿倒卖。

## 致谢

本项目参考 BetterWX 的微信内置 WAV 扫描与替换思路，并在桌面端补充了更完整的 UI、默认备份、在线铃声和状态检测能力。

