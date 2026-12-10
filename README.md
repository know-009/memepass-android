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
| 새 밈 자동 알림 | 2시간마다 백그라운드에서 `ITEMS[0]` 을 확인해 1위가 바뀌면 **"🔥 새 밈 떴다: {제목}"** 알림 (WorkManager 주기 작업, 네트워크 연결 시에만, 부팅·앱 실행 때 재등록) |
| 자동 수집 | GitHub Actions 가 2시간마다 공개 소스(구글 트렌드 KR + 유튜브)에서 새 밈을 찾아 RTDB 1위 자리에 넣음 (API 키 불필요) |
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

### 새 밈 자동 알림 (2시간)

- 주기: `app/src/main/java/com/know/memepass/MemeCheckWorker.kt` 의 `PeriodicWorkRequestBuilder<MemeCheckWorker>(2, TimeUnit.HOURS)`
- 비교 기준: `SharedPreferences("memepass")` 의 `last_meme_title` ↔ RTDB `ITEMS[0].title`
- 첫 실행(저장된 제목 없음)은 지금 1위를 저장만 하고 알리지 않음. 알림을 보낸 뒤 새 제목을 저장해 같은 밈으로 두 번 울리지 않음.
- 문구: `strings.xml` 의 `new_meme_title`(🔥 새 밈 떴다: %1$s) / `new_meme_fallback`, 채널 `memepass_new_meme`

## 자동 밈 수집 (GitHub Actions · API 키 없음)

`.github/workflows/auto-meme-sync.yml` 이 **2시간마다**(UTC 기준 매 짝수 시 15분, KST 매 짝수 시 15분) 돌면서
`tools/auto_collect_memes.py` 로 새 밈을 찾습니다.

1. **Google Trends 한국 일간 급상승 RSS** — `https://trends.google.com/trending/rss?geo=KR`
2. **YouTube 한국 검색 결과** — `youtube.com/results` HTML 의 `ytInitialData` 파싱 (영상 ID·제목·채널·조회수·업로드 시점·길이)

정치·사건사고·주식/시세·스포츠 경기·날씨 같은 단순 뉴스는 버리고, 키워드 자체에 챌린지·밈·예능·숏폼·신조어·음악/게임/문화 신호가 있는 것만 후보로 삼습니다.
후보마다 유튜브에서 **제목에 그 키워드가 들어간 영상**을 찾아 조회수 5,000회 이상·60일 이내인 것을 고르고,
썸네일 `https://i.ytimg.com/vi/{id}/hqdefault.jpg` 가 HTTP 200 으로 열리는지 확인합니다.

```bash
python3 tools/auto_collect_memes.py --dry-run     # 수집·필터·썸네일 검증만 (DB 안 씀)
python3 tools/auto_collect_memes.py               # 새 밈이 있으면 RTDB PUT
python3 tools/test_auto_collect.py                # 네트워크 없이 도는 자체 점검
```

- 새 밈이 없거나 후보가 모두 걸러지면 **DB 를 건드리지 않고** `no new meme` 으로 끝납니다.
- 새 밈이 있으면 `ITEMS[0]` 에 넣고 10개를 유지하며, `updatedAt` 과 `SYNC.seen`(중복 방지 기록)을 함께 갱신합니다.
- 문체는 `~다.` / `~중.` 단정형만 씁니다(요체 금지, 스크립트가 검사).
- 수동 실행: Actions → **Auto Meme Sync** → Run workflow → `dry_run` 을 켜면 DB 를 건드리지 않고 검증만 합니다.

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
- `RECEIVE_BOOT_COMPLETED` — 재부팅 뒤 알림·주기 작업 재등록
- `SCHEDULE_EXACT_ALARM` / `USE_EXACT_ALARM` — 매일 08:30·19:00 정시 알림
