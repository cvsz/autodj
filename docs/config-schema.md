# Config schema — `config.toml`

All `config.toml` keys, their Python types, defaults, valid ranges/choices, and examples. The Default column describes values used when a key is absent. Examples may override those defaults.

## Core Bot Identity

| Key | Type | Default | Valid values | Example |
|-----|------|---------|--------------|---------|
| `bot_nick` | text | `"AutoDJ"` | any non-empty text | `bot_nick = "zAutoDJ"` |
| `admins` | list | `[]` | list of nick strings | `admins = ["Seaza", "N00M"]` |
| `prefix` | text | `"!"` | non-empty text | `prefix = "!"` |
| `lang` | choice | `"en"` | `"en"`, `"th"` | `lang = "th"` |

## Chat I/O (UI Automation / Log Tail / Console)

| Key | Type | Default | Valid values | Example |
|-----|------|---------|--------------|---------|
| `chat_reader` | choice | `"uia"` | `"uia"`, `"logtail"`, `"console"` | `chat_reader = "uia"` |
| `chat_sender` | choice | `"uia"` | `"uia"`, `"logtail"`, `"console"` | `chat_sender = "uia"` |
| `window_title_re` | regex | `".*"` | valid regex | `window_title_re = ".*: ห้องสนทนา"` |
| `process_re` | regex | `"(?i)camfrog"` | valid regex | `process_re = "(?i)camfrog"` |
| `window_exclude_re` | regex | `""` | valid regex | `window_exclude_re = ""` |
| `window_index` | integer | `0` | >= 0 | `window_index = 0` |
| `auto_discover` | bool | `true` | `true`/`false` | `auto_discover = true` |
| `view_kind` | choice | `"auto"` | `"auto"`, `"web"`, `"text"` | `view_kind = "web"` |
| `send_mode` | choice | `"auto"` | `"auto"`, `"background"`, `"foreground"` | `send_mode = "auto"` |
| `send_verify` | bool | `true` | `true`/`false` | `send_verify = true` |
| `web_strict_body` | bool | `true` | `true`/`false` | `web_strict_body = true` |
| `web_view_title` | text | `"wb-log-room-data"` | any text | `web_view_title = "wb-log-room-data"` |
| `web_input_title` | text | `"wb-edit-data"` | any text | `web_input_title = "wb-edit-data"` |
| `view_type` | text | `"Document"` | any text | `view_type = "Document"` |
| `view_index` | integer | `0` | any integer | `view_index = 0` |
| `input_type` | text | `"Edit"` | any text | `input_type = "Edit"` |
| `input_index` | integer | `-1` | any integer | `input_index = -1` |
| `log_path` | text | `""` | any text | `log_path = ""` |
| `log_encoding` | text | `"utf-8"` | any text | `log_encoding = "utf-8"` |
| `line_regex` | regex | `(?P<user>...)(?P<text>...)` | valid regex, named groups `user` & `text` | `line_regex = "^...(?P<user>...): (?P<text>.+)$"` |

## Media Playback (mpv / yt-dlp)

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `mpv_path` | text | `"mpv"` | any text | `mpv_path = "mpv/mpv.exe"` |
| `ytdlp_path` | text | `""` | any text (`""` = auto) | `ytdlp_path = ""` |
| `youtube_cookies_file` | text | `""` | any text | `youtube_cookies_file = ""` |
| `youtube_cookies_browser` | text | `""` | any text | `youtube_cookies_browser = ""` |
| `youtube_ca_bundle` | text | `""` | any text | `youtube_ca_bundle = ""` |
| `yt_format` | text | `"bestaudio[ext=m4a]/bestaudio/best"` | any text | `yt_format = "bestaudio[ext=m4a]/bestaudio/best"` |
| `yt_cache_secs` | float | `10.0` | 0–300 | `yt_cache_secs = 10.0` |
| `yt_network_timeout` | float | `30.0` | 5–300 | `yt_network_timeout = 30.0` |
| `yt_retries` | int | `10` | 1–100 | `yt_retries = 10` |
| `yt_fragment_retries` | int | `10` | 1–100 | `yt_fragment_retries = 10` |
| `audio_device` | text | `""` | empty (mpv default), `"auto"`, or a device identifier | `audio_device = "auto"` |
| `volume` | int | `70` | 0–100 | `volume = 70` |
| `audio_fade` | bool | `true` | `true`/`false` | `audio_fade = true` |
| `audio_fade_in_sec` | float | `1.2` | 0.1–10 | `audio_fade_in_sec = 1.2` |
| `audio_fade_out_sec` | float | `1.5` | 0.1–10 | `audio_fade_out_sec = 1.5` |
| `audio_normalize` | bool | `false` | `true`/`false` | `audio_normalize = false` |
| `mpv_timeout` | float | `0.0` | 0–3600 | `mpv_timeout = 30.0` |

## Local Music Library & TTS

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `music_dirs` | list | `[]` | list of path strings | `music_dirs = ["C:/Music"]` |
| `autoplay_sources` | list | `[]` | list of paths/URLs | `autoplay_sources = []` |
| `shuffle` | bool | `true` | `true`/`false` | `shuffle = true` |
| `tts_voice` | text | `""` | any text | `tts_voice = ""` |
| `tts_rate` | int | `170` | any int | `tts_rate = 170` |
| `tts_duck` | int | `25` | 0–100 | `tts_duck = 25` |

## Request / Queue Limits

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `allowed_hosts` | list | `["youtube.com", "youtu.be", "music.youtube.com"]` | list of host strings | `allowed_hosts = ["youtube.com"]` |
| `max_requests_per_user` | int | `3` | 1–1000 | `max_requests_per_user = 3` |
| `max_queue` | int | `50` | 1–100000 | `max_queue = 50` |
| `max_duration` | int | `900` | 1–604800 | `max_duration = 900` |
| `voteskip_threshold` | int | `3` | 1–1000 | `voteskip_threshold = 3` |
| `cooldown` | float | `0.5` | 0–3600 | `cooldown = 3.0` |
| `send_interval` | float | `1.5` | 0–3600 | `send_interval = 1.5` |
| `max_msg_len` | int | `180` | 20–2000 | `max_msg_len = 180` |
| `announce_next` | bool | `true` | `true`/`false` | `announce_next = true` |

## "What song is this?" auto-reply

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `np_question_reply` | bool | `true` | `true`/`false` | `np_question_reply = true` |
| `np_question_keywords` | list | `["เพลงอะไร", "เพลงไร", "เพลงชื่อ", "ชื่อเพลง", "เพลงนี้ชื่อ", "what song", "whats playing", "what's playing", "song name"]` | list of strings | `np_question_keywords = ["what song"]` |
| `np_question_cooldown` | float | `20.0` | 0–3600 | `np_question_cooldown = 20.0` |

## Now-playing / up-next templates

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `msg_now` | text | `""` | any text (empty = built-in) | `msg_now = "Now: {title}"` |
| `msg_next` | text | `""` | any text (empty = built-in) | `msg_next = "Next: {title}"` |
| `ui_theme` | choice | `"zplayer-dark"` | `zplayer-dark`, `zplayer-neon`, `zplayer-light` | `ui_theme = "zplayer-neon"` |

## Auto Launch (Windows)

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `auto_launch` | bool | `false` | `true`/`false` | `auto_launch = false` |
| `camfrog_exe` | text | `""` | any text | `camfrog_exe = "C:/Camfrog/Camfrog.exe"` |
| `client_title_re` | regex | `".*"` | valid regex | `client_title_re = ".*"` |
| `room` | text | `""` | any text | `room = "ZeaZDev"` |
| `join_uri_template` | text | `""` | any text, `{room}` placeholder | `join_uri_template = "camfrog:join:{room}"` |
| `launch_timeout` | int | `60` | any int | `launch_timeout = 60` |

## Moderation & Security

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `blocked_users` | list | `[]` | list of nick strings | `blocked_users = ["spammer"]` |
| `poll_interval` | float | `0.5` | 0.05–60 | `poll_interval = 0.5` |
| `im_require_room_presence` | bool | `true` | `true`/`false` | `im_require_room_presence = true` |
| `allow_play_in_room` | bool | `true` | `true`/`false` | `allow_play_in_room = true` |

## Logging

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `log_file` | text | `""` | any text | `log_file = ""` |
| `log_json` | bool | `false` | `true`/`false` | `log_json = false` |
| `log_json_fields` | list | `["request_id", "delivery_id", "user", "track_id", "generation", "attempt_id", "category", "stage", "state"]` | list of strings | `log_json_fields = ["request_id", "user"]` |

## Playlist Persistence

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `playlist_file` | text | `"playlist.json"` | any text (`""` = disable) | `playlist_file = "playlist.json"` |
| `playlist_dir` | text | `""` | any text (`""` = disabled) | `playlist_dir = ""` |
| `playlist_dir_autoload` | bool | `false` | `true`/`false` | `playlist_dir_autoload = false` |

## YouTube Search

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `search_limit` | int | `1` | 1–50 | `search_limit = 1` |

## Dynamic Moderation

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `voteskip_dynamic` | bool | `false` | `true`/`false` | `voteskip_dynamic = false` |
| `voteskip_dynamic_pct` | int | `30` | 1–100 | `voteskip_dynamic_pct = 30` |
| `user_request_limit` | int | `5` | 1–1000 | `user_request_limit = 5` |
| `rate_limit_window` | float | `300.0` | 10–86400 | `rate_limit_window = 300.0` |
| `voteskip_cooldown` | float | `10.0` | 1–3600 | `voteskip_cooldown = 10.0` |

## Auto-reply (Scheduled Ads/Messages)

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `auto_reply_enabled` | bool | `false` | `true`/`false` | `auto_reply_enabled = true` |
| `auto_reply_interval` | float | `300.0` | 60–86400 | `auto_reply_interval = 60.0` |
| `auto_reply_file` | text | `"ads-list.json"` | any text | `auto_reply_file = "ads-list.json"` |

## IM Auto-reply

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `im_auto_reply_enabled` | bool | `true` | `true`/`false` | `im_auto_reply_enabled = true` |
| `im_auto_reply_message` | text | `"Thanks for your message! I'm a bot and will respond when I can. Use !help for commands."` | any text | `im_auto_reply_message = "..."` |
| `im_auto_reply_cooldown` | float | `5.0` | 0–86400 | `im_auto_reply_cooldown = 60.0` |
| `im_join_room_message` | text | `"กรุณาเข้าห้อง camfrog:join:{room} ก่อนขอเพลงครับ"` | any text (`""` = none) | `im_join_room_message = ""` |

## Autoplay

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `default_track` | text | `""` | any text (`""` = pool only) | `default_track = "https://youtu.be/..."` |
| `autoplay_idle_timeout` | float | `30.0` | 0–86400 | `autoplay_idle_timeout = 30.0` |

## Admin Greeting

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `admin_greeting_enabled` | bool | `true` | `true`/`false` | `admin_greeting_enabled = true` |
| `admin_greeting_message` | text | `"สวัสดีครับแอดมิน {admin} ยินดีต้อนรับกลับมา!"` | any text, `{admin}` field | `admin_greeting_message = "Welcome {admin}!"` |
| `admin_greeting_cooldown` | float | `3600.0` | 60–86400 | `admin_greeting_cooldown = 3600.0` |

## IM Viewer

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `im_viewer_enabled` | bool | `true` | `true`/`false` | `im_viewer_enabled = true` |

## Font/Style Customization (GUI Preview Only)

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `message_style` | table | font Tahoma 14 #FF0000 bold | `font_family`, `font_size` (8–72), `font_color` (hex `#RRGGBB`), `bold`, `italic`, `underline` | `message_style = { font_family = "Tahoma", font_size = 14, font_color = "#FF0000", bold = true }` |

*Camfrog desktop client does NOT support rich text in outgoing messages. This configuration is used ONLY for the FontEditor preview panel in the GUI. Sent messages are always plain text via UIA.*

## Admin Mic Mute/Unmute

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `admin_mute_mic` | bool | `true` | `true`/`false` | `admin_mute_mic = true` |
| `admin_unmute_mic` | bool | `true` | `true`/`false` | `admin_unmute_mic = true` |
| `mute_enabled` | bool | `false` | `true`/`false` | `mute_enabled = false` |

## Block/Unblock User

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `admin_block_user` | bool | `false` | `true`/`false` | `admin_block_user = false` |
| `admin_unblock_user` | bool | `false` | `true`/`false` | `admin_unblock_user = false` |

## Block/Unblock Bot

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `admin_block_bot` | bool | `true` | `true`/`false` | `admin_block_bot = true` |
| `admin_unblock_bot` | bool | `true` | `true`/`false` | `admin_unblock_bot = true` |

## Kick/Ban/Unban User

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `admin_kick_user` | bool | `true` | `true`/`false` | `admin_kick_user = true` |
| `admin_ban_user` | bool | `true` | `true`/`false` | `admin_ban_user = true` |
| `admin_unban_user` | bool | `true` | `true`/`false` | `admin_unban_user = true` |

## Punish User/Bot

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `admin_punish_user` | bool | `true` | `true`/`false` | `admin_punish_user = true` |
| `admin_punish_bot` | bool | `true` | `true`/`false` | `admin_punish_bot = true` |

## Delete Message

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `admin_delete_message_enabled` | bool | `true` | `true`/`false` | `admin_delete_message_enabled = true` |

## Welcome Message

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `welcome_message_enabled` | bool | `true` | `true`/`false` | `welcome_message_enabled = true` |
| `welcome_message_message` | text | `"ยินดีต้อนรับ {user} เข้าสู่ {room} สถานีเพลง อัตโนมัติ 24/7 ชั่วโมง"` | any text, `{user}`, `{room}` fields | `welcome_message_message = "Welcome {user}!"` |
| `welcome_message_cooldown` | float | `3600.0` | 60–86400 | `welcome_message_cooldown = 3600.0` |
| `welcome_message_delay` | float | `0.0` | 0–3600 | `welcome_message_delay = 0.0` |
| `join_line_regex` | regex | join/entered/เข้าสู่ห้อง | valid regex, `(?P<user>...)` group | `join_line_regex = "^...(?P<user>...) has joined"` |

## Mic/DJ Greeting

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `mic_greeting_enabled` | bool | `true` | `true`/`false` | `mic_greeting_enabled = true` |
| `mic_greeting_message` | text | `""` | any text (`""` = localized default) | `mic_greeting_message = ""` |
| `mic_greeting_cooldown` | float | `300.0` | 0–86400 | `mic_greeting_cooldown = 300.0` |
| `mic_notice_senders` | list | `[]` | list of nick strings | `mic_notice_senders = ["ZeazBot"]` |
| `mic_greeting_ignore` | list | `[]` | list of nick strings | `mic_greeting_ignore = []` |
| `greeting_ignore` | list | `[]` | list of nick strings | `greeting_ignore = ["ZeazBot"]` |
| `greeting_ignore_regex` | regex | `"(?i)bot$"` | valid regex (`""` = off) | `greeting_ignore_regex = "(?i)bot$"` |

## Camfrog RE Integrations

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `gift_announce_enabled` | bool | `true` | `true`/`false` | `gift_announce_enabled = true` |
| `avatar_change_enabled` | bool | `true` | `true`/`false` | `avatar_change_enabled = true` |
| `status_indicator_enabled` | bool | `true` | `true`/`false` | `status_indicator_enabled = true` |
| `status_alert_enabled` | bool | `true` | `true`/`false` | `status_alert_enabled = true` |

## Webhook / API Integration

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `webhook_enabled` | bool | `false` | `true`/`false` | `webhook_enabled = false` |
| `webhook_host` | text | `"0.0.0.0"` | any text | `webhook_host = "0.0.0.0"` |
| `webhook_port` | int | `8080` | 1–65535 | `webhook_port = 8080` |
| `webhook_secret` | text | `""` | >= 16 chars required | `webhook_secret = "..."` |
| `webhook_rate_limit_per_ip` | int | `60` | 1–10000 | `webhook_rate_limit_per_ip = 60` |
| `webhook_cors_origins` | list | `["*"]` | list of origins | `webhook_cors_origins = ["*"]` |

## Config Hot Reload

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `config_hot_reload` | bool | `false` | `true`/`false` | `config_hot_reload = true` |

## Plugin System

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `plugins` | list | `["builtin.stats", "builtin.help"]` | list of module strings | `plugins = ["builtin.stats"]` |

## Auto-update

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `auto_update_enabled` | bool | `false` | `true`/`false` | `auto_update_enabled = false` |
| `auto_update_repo` | text | `"cvsz/autodj"` | any text | `auto_update_repo = "cvsz/autodj"` |
| `auto_update_check_interval` | float | `21600.0` | min 300 | `auto_update_check_interval = 21600.0` |
| `auto_update_asset` | text | `"zAutoDJ.exe"` | any text | `auto_update_asset = "zAutoDJ.exe"` |
| `auto_update_apply_on_start` | bool | `true` | `true`/`false` | `auto_update_apply_on_start = true` |

## AI answers (`!ai ask`)

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `ai_enabled` | bool | `true` | `true`/`false` | `ai_enabled = true` |
| `ai_api_key` | text | `""` | any text | `ai_api_key = "nvapi-..."` |
| `ai_base_url` | text | `"https://integrate.api.nvidia.com/v1"` | any text (https) | `ai_base_url = "https://integrate.api.nvidia.com/v1"` |
| `ai_model` | text | `"nvidia/llama-3.3-nemotron-super-49b-v1.5"` | any text | `ai_model = "nvidia/llama-3.3-nemotron-super-49b-v1.5"` |
| `ai_system_prompt` | text | `"You are AutoDJ, a music bot in a Camfrog room powered by NVIDIA AI. Keep replies short, friendly, and on-topic. Do not claim to play music unless asked."` | any text | `ai_system_prompt = "You are AutoDJ..."` |
| `ai_max_chars` | int | `200` | 1–2000 | `ai_max_chars = 200` |
| `ai_user_cooldown` | float | `5.0` | 0–86400 | `ai_user_cooldown = 30.0` |

## Multi-platform streaming `[streams]`

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `streams.enabled` | bool | `false` | `true`/`false` | `streams.enabled = false` |
| `streams.registry_ttl_seconds` | float | `86400.0` | > 0 | `streams.registry_ttl_seconds = 86400.0` |
| `streams.max_concurrent_streams` | int | `16` | 1–256 | `streams.max_concurrent_streams = 16` |

### `[streams.auth]`

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `streams.auth.enable` | bool | `false` | `true`/`false` | `streams.auth.enable = false` |
| `streams.auth.jwt_secret` | text | `"REPLACE_ME..."` | >= 32 chars | `streams.auth.jwt_secret = "..."` |
| `streams.auth.api_keys` | list | `["REPLACE_ME..."]` | >= 16 chars each | `streams.auth.api_keys = ["key1"]` |
| `streams.auth.allow_anonymous` | bool | `false` | `true`/`false` | `streams.auth.allow_anonymous = false` |

### `[streams.recorder]`

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `streams.recorder.enable` | bool | `false` | `true`/`false` | `streams.recorder.enable = false` |
| `streams.recorder.path` | text | `"$APPDATA/zAutoDJ/recordings"` | any text | `streams.recorder.path = "..."` |
| `streams.recorder.ffmpeg_path` | text | `"ffmpeg"` | any text | `streams.recorder.ffmpeg_path = "ffmpeg"` |
| `streams.recorder.max_active` | int | `64` | 1–256 | `streams.recorder.max_active = 64` |

### `[streams.transcoder]`

| Key | Type | Default | Range | Example |
|-----|------|---------|-------|---------|
| `streams.transcoder.enable` | bool | `false` | `true`/`false` | `streams.transcoder.enable = false` |
| `streams.transcoder.worker_count` | int | `2` | 1–16 | `streams.transcoder.worker_count = 2` |
| `streams.transcoder.ffmpeg_path` | text | `"ffmpeg"` | any text | `streams.transcoder.ffmpeg_path = "ffmpeg"` |
| `streams.transcoder.gpu_enabled` | bool | `false` | `true`/`false` | `streams.transcoder.gpu_enabled = false` |
| `streams.transcoder.output_format` | text | `"hls"` | `"hls"` | `streams.transcoder.output_format = "hls"` |

### `[[streams.abr_ladder]]` (repeatable table)

| Key | Type | Example |
|-----|------|---------|
| `streams.abr_ladder[].name` | text | `"1080p"` |
| `streams.abr_ladder[].width` | int | `1920` |
| `streams.abr_ladder[].height` | int | `1080` |
| `streams.abr_ladder[].bitrate` | int | `5000000` |
| `streams.abr_ladder[].frame_rate` | int | `30` |
| `streams.abr_ladder[].audio_bitrate` | int | `192000` |

### `[streams.platforms.<platform>]`

Allowed platforms: `camfrog`, `youtube`, `tiktok`, `facebook`. Each has an `enable` bool plus platform-specific keys (see `config.example.toml`).

## Validation behavior

- Unknown settings raise `ConfigError` with a close-match suggestion.
- Type mismatches raise `ConfigError` with the exact file line and a `^` marker.
- Choices, ranges, and regexes are validated against `_CHOICES`, `_RANGES`, and `_REGEXES` in `autodj/config.py`.
- Regex keys must compile; write them in single quotes so backslashes are preserved.
- The `streams.auth.jwt_secret` placeholder (`REPLACE_ME...`) must be >= 32 chars when auth is enabled; each API key >= 16 chars.
