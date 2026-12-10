# 밈패스 (MemePass) — Android

실시간 밈·유행 1~10위, 신조어 30, 6개월 주간 순위를 한 화면에서 보는 안드로이드 앱입니다.
화면(UI)은 피클 미니앱 `밈패스 (MemePass)` 를 그대로 옮겼고, 앱은 그 화면을 WebView 로 띄웁니다.

## 들어 있는 기능

| 기능 | 설명 |
| --- | --- |
| 화면 100% 그대로 | `app/src/main/assets/index.html` + `img_01.jpg`~`img_10.jpg` (미니앱 빌드 결과 그대로) |
| 실시간 데이터 | 실행할 때마다 Firebase RTDB `/memepass/data.json` 을 받아 밈·신조어·주간 순위를 다시 그림 |
| 실시간 사진 | 데이터의 `imgUrl`(또는 `https://` 인 `img`)로 새 밈 썸네일을 원격에서 바로 표시, 실패 시 번들 이미지로 폴백 |
| 설정 창 | 전체보기 헤더의 ⚙️ 설정 — 다크/화이트 테마 전환(고른 테마는 기기에 저장), 매일 알림·버전 안내 |
| 기본 데이터 | 네트워크가 없거나 실패하면 앱에 들어 있는 데이터 그대로 (직전 수신본은 localStorage 캐시) |
| 외부 링크 | 유튜브·인스타·틱톡 링크는 확인창 없이 즉시 외부 앱/브라우저로 (`shouldOverrideUrlLoading` → `Intent.ACTION_VIEW`) |
| 매일 알림 | 08:30 · 19:00 "🔥 실시간 밈 1~10위가 업데이트됐어요! 지금 확인해 보세요" (AlarmManager + NotificationChannel, 부팅 후 재등록) |
| 광고 | **없음** (AdMob SDK 미탑재) |

## 실시간 데이터 경로

```
PUT https://know-shared-memo-default-rtdb.firebaseio.com/memepass/data.json
```

`work/trend-story/_data.json` 과 같은 형식(`ITEMS` 10 · `WORDS` 30 · `ARCHIVE` 7)을 그대로 PUT 하면
앱이 다음 실행(또는 앱이 켜져 있는 동안 5분마다)에 새 내용을 반영합니다.

```bash
curl -X PUT -H 'Content-Type: application/json; charset=utf-8' \
  --data-binary @_data.json \
  'https://know-shared-memo-default-rtdb.firebaseio.com/memepass/data.json'
```

> **사진도 실시간 원격 로딩** — 각 밈 항목에 `imgUrl`(예: `https://raw.githubusercontent.com/know-009/memepass-android/main/live/images/img_01.jpg`)
> 또는 `img` 를 `https://` 주소로 넣으면 앱이 그 사진을 바로 띄웁니다. 원격 사진을 못 불러오면
> 앱에 번들된 `img_01.jpg`~`img_10.jpg` 로 자동 폴백합니다(오프라인에서도 화면이 깨지지 않음).
> 새 밈 사진은 `live/images/` 에 올리고 그 주소를 `imgUrl` 로 쓰면 됩니다 — 자세한 방법은 [`live/README.md`](live/README.md).
> 피클 미니앱은 외부 이미지를 불러오지 못하므로 늘 로컬 `img` 를 씁니다(`imgUrl` 이 있어도 무시).

## 화면 테마 (다크 / 화이트)

전체보기 헤더의 **⚙️ 설정** → **화면 테마**에서 `🌙 다크 모드` / `☀️ 화이트 모드` 를 고릅니다.
고른 테마는 `localStorage` (`memepass_theme`)에 저장되고, 앱에서는 같은 값이 `SharedPreferences`(`memepass/theme`)에도 남아
다음에 앱을 열 때 상태바 색까지 바로 맞춰집니다(`AndroidTheme.setTheme` 브리지).

## 알림 설정 위치

- 시각: `app/src/main/java/com/know/memepass/NotifyScheduler.kt` 의 `SLOTS` (분 단위, `8*60+30`, `19*60`)
- 문구: `app/src/main/res/values/strings.xml` 의 `notify_title` / `notify_text`
- 채널 이름: 같은 파일의 `notify_channel_name` / `notify_channel_desc`

## 빌드

GitHub Actions(`.github/workflows/build-apk.yml`)가 `main` 에 푸시될 때마다 디버그 APK 를 만듭니다.

```
gradle assembleDebug
# app/build/outputs/apk/debug/app-debug.apk
```

## 설치

폰 브라우저에서 릴리즈 APK 를 내려받아 설치합니다(출처를 알 수 없는 앱 설치 허용 필요).

- 릴리즈: https://github.com/know-009/memepass-android/releases

## 권한

- `INTERNET`, `ACCESS_NETWORK_STATE` — Firebase 실시간 데이터
- `POST_NOTIFICATIONS` — Android 13+ 알림 표시(첫 실행 시 요청)
- `RECEIVE_BOOT_COMPLETED` — 재부팅 뒤 알림 재등록
- `SCHEDULE_EXACT_ALARM` / `USE_EXACT_ALARM` — 매일 08:30·19:00 정시 알림
