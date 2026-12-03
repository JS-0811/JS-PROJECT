# PopTrans

글을 드래그하고 단축키 한 번 누르면 마우스 옆에 번역 팝업을 띄워 주는 macOS 앱입니다.

<img src="icon.png" width="96">

## 기능

- 드래그한 텍스트를 단축키(기본 `Control + Command + T`) 한 번으로 번역
- 마우스 커서 옆에 작은 팝업으로 표시, 끌어서 위치 이동 가능
- 원본 언어 / 번역 언어 직접 지정, 입력하면 언어 이름 자동 추천 (예: `en` → english)
- ⇄ 버튼으로 원본·번역 언어 맞바꾸기, 번역 결과 원클릭 복사
- Google 번역 엔드포인트 사용, 실패하면 MyMemory로 자동 전환
- 설정(언어, 단축키)은 `~/.poptrans.json`에 저장

## 설치 (macOS)

1. [python.org](https://www.python.org/downloads/macos/)에서 **Python 3.13** (또는 3.12)을 설치합니다. macOS 기본 Python 3.9는 Tk 8.5라서 창이 비어 보입니다.
2. 이 저장소를 받은 폴더에서 실행합니다.
   ```bash
   bash install_mac.sh
   ```
3. **시스템 설정 > 개인정보 보호 및 보안**의 **손쉬운 사용**과 **입력 모니터링** 두 곳에 스크립트가 알려 주는 `Python.app`을 추가하고 켭니다.
4. `open ~/Applications/PopTrans.app`으로 실행합니다. 로그인할 때 자동으로 실행되도록 등록됩니다.

## 문제 해결

- 로그: `cat ~/Library/Logs/PopTrans.log`
- `This process is not trusted!`가 보이면 3번 권한 설정이 Python.app에 적용되지 않은 것입니다.

## 구성

| 파일 | 설명 |
| --- | --- |
| `poptrans.py` | 앱 본체 (tkinter + pynput) |
| `install_mac.sh` | 가상환경 생성, `.app` 생성, 로그인 자동 실행 등록 |
| `PopTrans.icns` / `icon.png` | 앱 아이콘 |
