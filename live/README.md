# live/images — 앱이 실시간으로 불러오는 사진

`live/images/` 는 **밈패스 APK 가 Firebase 데이터(`/memepass/data.json`)를 받아 그릴 때 쓰는 원격 사진**을 두는 곳입니다.
앱 화면(UI)은 `app/src/main/assets/index.html` 이 그대로 그리고, 사진 주소만 데이터에서 받아 옵니다.

## 주소 규칙

공개 저장소이므로 아래 주소가 로그인 없이 바로 열립니다.

```
https://raw.githubusercontent.com/know-009/memepass-android/main/live/images/<파일이름>
https://cdn.jsdelivr.net/gh/know-009/memepass-android@main/live/images/<파일이름>
```

현재 10장(`img_01.jpg`~`img_10.jpg`)이 앱에 번들된 기본 썸네일과 같은 파일로 들어 있습니다.

## 새 밈 사진을 올리는 방법

1. 새 밈의 썸네일을 **정사각(720×720 권장) JPG**로 준비한다.
2. 파일을 `live/images/` 에 올린다(이름은 겹치지 않게, 예: `img_20261211_gotgam.jpg`).
3. 커밋·푸시한 뒤 `https://raw.githubusercontent.com/.../live/images/<파일이름>` 이 열리는지 확인한다.
4. `work/trend-story/_data.json` 의 그 밈 항목에 `imgUrl` 을 넣고 Firebase
   `PUT https://know-shared-memo-default-rtdb.firebaseio.com/memepass/data.json` 로 올린다.

```json
{ "id": 1, "img": "img_01.jpg", "imgUrl": "https://raw.githubusercontent.com/know-009/memepass-android/main/live/images/img_01.jpg", "title": "곶감 챌린지", ... }
```

유튜브 영상이 있는 밈이면 파일을 올리지 않고 실제 썸네일 주소를 그대로 써도 된다.

```
https://i.ytimg.com/vi/<영상ID>/hqdefault.jpg     (또는 maxresdefault.jpg)
```

## 앱이 주소를 고르는 순서

| 순서 | 값 | 설명 |
| --- | --- | --- |
| 1 | `imgUrl` (http/https) | 있으면 그 주소로 사진을 띄운다 |
| 2 | `img` 가 http/https | 주소면 그대로 쓴다 |
| 3 | `img` 가 파일 이름 | 앱에 번들된 로컬 썸네일(`img_01.jpg`~`img_10.jpg`) |
| 실패 | `onerror` | 그 자리의 로컬 썸네일로 되돌린다(오프라인·주소 오류) |

미니앱(`mini-apps/trend-story/`)은 외부 이미지를 불러오지 못하므로 늘 로컬 `img` 를 씁니다.
`_data.json` 에 `imgUrl` 이 있어도 미니앱 화면은 바뀌지 않습니다.
