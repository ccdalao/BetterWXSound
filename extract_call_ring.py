import re
from pathlib import Path


DLL_PATH = Path("Weixin.dll")
OUT_DIR = Path("default_sounds")
OUT_PATH = OUT_DIR / "Default_Call_Ring.wav"

TARGET_SOUND_INDEX = 3
KNOWN_CALL_RING_LENGTH = 0x000857AE
WAV_PATTERN = re.compile(b"RIFF....WAVEfmt", re.DOTALL)


def main():
    if not DLL_PATH.exists():
        print(f"未找到 {DLL_PATH.resolve()}")
        return 1

    data = DLL_PATH.read_bytes()
    matches = [match.start() for match in WAV_PATTERN.finditer(data)]

    print(f"已读取：{DLL_PATH.resolve()}")
    print(f"发现 WAV 资源数量：{len(matches)}")

    for index, offset in enumerate(matches):
        if offset < 4:
            continue

        length = int.from_bytes(data[offset - 4:offset], "big")
        print(f"Sound {index}: offset=0x{offset:08X}, length=0x{length:08X}")

        if index == TARGET_SOUND_INDEX:
            if length != KNOWN_CALL_RING_LENGTH:
                print(f"提示：当前 Sound 3 长度为 0x{length:08X}，不是常见值 0x{KNOWN_CALL_RING_LENGTH:08X}，将按当前 DLL 实际长度提取。")

            wav_data = data[offset:offset + length]
            if not (len(wav_data) >= 16 and wav_data[:4] == b"RIFF" and wav_data[8:15] == b"WAVEfmt"):
                print("Sound 3 命中，但内容不是有效 WAV。")
                return 2

            OUT_DIR.mkdir(exist_ok=True)
            OUT_PATH.write_bytes(wav_data)
            print(f"已提取通话来电铃声：{OUT_PATH.resolve()}")
            print(f"文件大小：{len(wav_data)} 字节，0x{len(wav_data):08X}")
            return 0

    print("未找到 Sound 3 通话来电铃声。")
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
