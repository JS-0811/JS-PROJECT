#!/bin/bash
# PopTrans 설치 스크립트 (macOS)
# 사용법: poptrans.py 와 같은 폴더에서  bash install_mac.sh
set -e
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_HOME="$HOME/Library/Application Support/PopTrans"
APP="$HOME/Applications/PopTrans.app"
LOG="$HOME/Library/Logs/PopTrans.log"
PLIST="$HOME/Library/LaunchAgents/com.jusung.poptrans.plist"

echo "== 1. Python / tkinter 확인"
PY=""
for c in /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if [ -x "$c" ] && "$c" -c "import tkinter,sys; sys.exit(0 if tkinter.TkVersion>=8.6 else 1)" 2>/dev/null; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  echo "Tk 8.6 이상이 포함된 Python이 필요합니다 (Mac 기본 Python 3.9는 창이 비어 보입니다)."
  echo "https://www.python.org/downloads/macos/ 에서 최신 macOS 설치 파일을 받아 설치한 뒤 이 스크립트를 다시 실행하세요."
  open "https://www.python.org/downloads/macos/"
  exit 1
fi
echo "   사용할 Python: $PY ($("$PY" --version))"

echo "== 2. 전용 가상환경에 패키지 설치"
mkdir -p "$APP_HOME"
cp "$SRC_DIR/poptrans.py" "$APP_HOME/"
rm -rf "$APP_HOME/venv"
"$PY" -m venv "$APP_HOME/venv"
"$APP_HOME/venv/bin/pip" install -q --upgrade pip
"$APP_HOME/venv/bin/pip" install -q "pynput>=1.8" pyperclip deep-translator pyobjc-framework-Quartz certifi

echo "== 3. .app 만들기 ($APP)"
mkdir -p "$APP/Contents/MacOS"
cat > "$APP/Contents/MacOS/PopTrans" <<EOF
#!/bin/bash
exec "$APP_HOME/venv/bin/python" "$APP_HOME/poptrans.py" >>"$LOG" 2>&1
EOF
chmod +x "$APP/Contents/MacOS/PopTrans"
mkdir -p "$APP/Contents/Resources"
cp "$SRC_DIR/PopTrans.icns" "$APP/Contents/Resources/"
cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>PopTrans</string>
  <key>CFBundleIdentifier</key><string>com.jusung.poptrans</string>
  <key>CFBundleExecutable</key><string>PopTrans</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>CFBundleIconFile</key><string>PopTrans</string>
</dict></plist>
EOF

echo "== 4. 로그인 시 자동 실행 등록"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.jusung.poptrans</string>
  <key>ProgramArguments</key><array><string>/usr/bin/open</string><string>-a</string><string>$APP</string></array>
  <key>RunAtLoad</key><true/>
</dict></plist>
EOF
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"

echo
echo "완료! 이제 아래 권한을 켜 주세요 (처음 한 번):"
PYAPP="$(dirname "$(dirname "$("$PY" -c 'import sys,os;print(os.path.realpath(sys.executable))')")")/Resources/Python.app"
echo "  손쉬운 사용, 입력 모니터링 두 곳에 아래 앱을 '+'로 추가하고 켜세요:"
echo "  $PYAPP"
open -R "$PYAPP" || true
echo "권한을 켠 뒤:  open \"$APP\""
echo "문제가 생기면 로그 확인:  cat \"$LOG\""
open "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility" || true
