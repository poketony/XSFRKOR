# XS2 체험판 종료 영상

`sc7099.sb`가 `runtime.mpeg2("t010700")`으로 재생하는 `movie/t010700.sfd`만 교체한다. `t010700.txt`는 별도의 자막 스크립트이며 이 작업으로 바뀌지 않는다.

1. 편집본을 영상 1트랙과 음성 1트랙이 들어 있는 `t010700_KOR.mp4`로 이 폴더에 내보낸다. 두 트랙의 시작과 끝을 맞춘다. 입력 화면 전체가 원본의 512×448 저장 프레임에 대응하도록 편집한다.
2. 자막이 있으면 UTF-8로 저장한 `t010700_KOR.srt`를 MP4 옆에 둔다. MP4에는 자막을 미리 입히지 않는다. 리빌드가 SRT를 영상에 직접 입히며 MP4는 덮어쓰지 않는다.
3. 루트에서 `.\Rebuild.bat --no-pause`를 실행한다. 출력은 `rebuilt/EXP/FILES/movie/t010700.sfd`다. 영상·음성을 MPEG-1 29.97fps와 ADX 48kHz 스테레오로 인코딩한다. SofdecStream 헤더와 패킷 시간표를 맞춘 뒤 음성 길이와 처음부터 끝까지 디코딩한 영상 프레임 수를 검사한다. 원본의 178,673,664바이트 할당을 넘으면 산출하지 않는다.
4. 외부 ROM 작업 폴더의 `UNPACKED/EXP/FILES/movie/t010700.sfd`에 검증된 결과를 수동으로 반영하고 외부 ROM 리빌더를 실행한다. `t010700.txt`는 이 영상의 필수 동반 파일이 아니다.

MP4와 SRT가 없으면 변환 단계와 출력이 생기지 않는다. 이전 빌드에서 생성한 SFD는 해시가 일치할 때만 `rebuilt`에서 치운다. 이미 외부 ROM 작업 폴더에 옮긴 SFD는 원본으로 돌아갈 때 그쪽에서도 별도로 치운다. MP4·SRT·폰트·변환 도구가 그대로면 검증한 SFD를 재사용한다. 영상 작업 파일은 Git에 올리지 않는다.

## 자막 서식

가로 자막은 최대 두 줄이다. 한글·쉼표·마침표는 a예서체(`KoreanYSB`), 나머지 문자·기호는 `Reishoreiryu`를 사용한다. `[VERT]`로 시작하는 줄은 XS1 방식대로 Windows 돋움으로 세로 배치한다. 512×448 기준 검은 외곽선은 1.25픽셀, 드롭 섀도는 1픽셀, 자간은 0.5픽셀이다. 일반 띄어쓰기만 65% 폭으로 줄이며 전각 공백과 의도적으로 넣은 패딩은 유지한다. 일본어 자막을 가리던 검은 덮개나 번짐 레이어는 넣지 않는다. 잘리는 줄이나 선택한 폰트에 없는 글자는 자막 번호와 함께 오류로 알린다.

가로 폰트는 이 폴더의 `fonts/a_yeseo.ttf`와 `fonts/BGREIRR.TTF`에서 읽는다. 로컬 사본만 사용하며 다른 프로젝트를 참조하거나 수정하지 않는다. 폰트 파일은 Git에 올리지 않는다. `[VERT]`는 Windows의 돋움이 설치되어 있어야 한다. SRT가 없으면 폰트 없이도 변환할 수 있다.

## 변환 도구

FFmpeg의 `ffmpeg`, `ffprobe`와 `-M 1` 옵션을 지원하는 [SFD_Muxer](https://github.com/nebulas-astra/SFD_Muxer/tree/40a4fcbff24a30201464523816bb4470e03f3976)가 필요하다. Windows에서 멀티플렉서는 `.build-cache/tools/SFD_Muxer_V2.exe` 또는 PATH의 `SFD_Muxer.exe`를 사용한다. 파일명의 `V2`는 `-M`을 지원하는 도구를 구분하며, 원본의 컨테이너를 만드는 옵션은 `-M 1`이다. 리빌드가 도구를 다운로드하거나 설치하지 않는다.

## 원본 추출

원본 3개 청크가 있는 EXP 폴더를 넘기면, 전체 아카이브의 복사본을 만들지 않고 필요한 영상만 추출한다. 아래는 저장소 루트에서 실행하는 예다.

```powershell
python -B tools/freaks/exp_ending_video.py "C:\Users\JO\Desktop\XENO_ARC\Xenosaga\XenosagaFreaks\UNPACKED\EXP" "video/EXP/t010700.sfd"
```

편집 프로그램이 SFD를 열지 못하면 FFmpeg로 작업용 MP4를 만들 수 있다. 결과 프레임의 크기는 바꾸지 않는다.

```powershell
ffmpeg -n -threads 1 -i video/EXP/t010700.sfd -map 0:v:0 -map 0:a:0 -c:v libx264 -threads:v 1 -crf 16 -c:a aac -b:a 256k video/EXP/t010700_edit.mp4
```
