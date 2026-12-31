"""Build the emulation copy of the firmware in emulation/work/. Originals in ../system are not changed.

Run from an ESP-IDF 5.3.1 terminal:  python make_emu.py
"""
import shutil, subprocess, sys, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC, WORK = HERE.parent / "system", HERE / "work"

def patch(path, old, new):
    s = path.read_text(encoding="utf-8")
    if s.count(old) != 1:
        sys.exit(f"{path.name}: expected text not found, the source has changed: {old[:60]!r}")
    path.write_text(s.replace(old, new), encoding="utf-8")

shutil.rmtree(WORK, ignore_errors=True)
for part in ("components", "firmware", "host"):
    shutil.copytree(SRC / part, WORK / part, ignore=shutil.ignore_patterns("build*", "sdkconfig", "sdkconfig.old", "__pycache__"))
subprocess.run([sys.executable, str(WORK / "host" / "keys.py")], check=True)  # keeps existing test keys

# 1. No Wi-Fi radio in the emulator. Random numbers are then NOT true random.
radio = WORK / "components" / "bsp" / "src" / "radio.c"
text = radio.read_text(encoding="utf-8")
a, b = text.index("bool bsp_radio_start(void)"), text.index("bool bsp_radio_running(void)")
radio.write_text(text[:a] + "bool bsp_radio_start(void)\n{\n    s_running = true; /* EMULATION ONLY */\n    return s_running;\n}\n\n" + text[b:], encoding="utf-8")

# 2. No analog input in the emulator: the sensor reading is supplied by the PC ("value <0..4095>").
node = WORK / "firmware" / "sensor" / "main" / "main.c"
patch(node, "static int s_stim;\n", "static int s_stim;\nstatic int s_value; /* EMULATION ONLY */\n")
patch(node, "return bsp_adc_read(&s_adc);", "return s_value;")
patch(node, '    } else if (argc == 1 && strcmp(argv[0], "obs") == 0) {',
      '    } else if (argc == 2 && strcmp(argv[0], "value") == 0 && codec_parse_u64(argv[1], 4095, &v)) {\n'
      '        s_value = (int)v;\n        bsp_console_print(NULL, "#OK");\n'
      '    } else if (argc == 1 && strcmp(argv[0], "obs") == 0) {')

idf = [sys.executable, str(Path(os.environ["IDF_PATH"]) / "tools" / "idf.py")]
for app in ("authority", "sensor"):
    d = WORK / "firmware" / app
    subprocess.run(idf + ["build"], cwd=d, check=True)
    subprocess.run([sys.executable, "-m", "esptool", "--chip", "esp32", "merge_bin", "--fill-flash-size", "4MB",
                    "-o", "flash.bin", "@flash_args"], cwd=d / "build", check=True)
print("\nBuilt. Now run:  python emu_check.py")
