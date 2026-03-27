# Instagram Video Downloader — iPhone Shortcut

Download Instagram videos (posts, reels, IGTV) directly to your Camera Roll using an iPhone Shortcut backed by a lightweight self-hosted API.

## How It Works

```
┌──────────────┐      ┌──────────────┐      ┌──────────────────┐
│  iPhone       │ GET  │  Your API    │ yt-dlp│  Instagram CDN   │
│  Shortcut     │─────▶│  Server      │──────▶│  (scontent.cdn…) │
│               │◀─────│              │◀──────│                  │
│  saves .mp4   │ JSON │  /extract    │  info │                  │
└──────────────┘      └──────────────┘      └──────────────────┘
```

1. Share an Instagram post/reel to the Shortcut (or paste the URL)
2. The Shortcut calls your API's `/extract` endpoint
3. The API uses `yt-dlp` to resolve the direct CDN video URL
4. The Shortcut downloads the `.mp4` from the CDN and saves it to Photos

## Setup

### 1. Deploy the API Server

#### Option A: Docker (recommended)

```bash
cd api
docker build -t ig-downloader .
docker run -d -p 8080:8080 --name ig-downloader ig-downloader
```

#### Option B: Run directly

```bash
cd api
pip install -r requirements.txt
python app.py
```

The API listens on port `8080` by default (set `PORT` env var to change).

#### Optional: Instagram Cookies

For private or age-gated content, export your Instagram cookies to a Netscape-format file and set:

```bash
export INSTAGRAM_COOKIES_FILE=/path/to/cookies.txt
```

### 2. Create the iPhone Shortcut

Open the **Shortcuts** app on your iPhone and build the shortcut using the steps defined in `shortcut/InstagramVideoDownloader.shortcut.json`:

1. **Receive input** from Share Sheet (accepts URLs) or get Clipboard
2. **If** input is empty → **Ask for Input** (URL type, prompt: "Paste Instagram video URL:")
3. **URL Encode** the input
4. **Get Contents of URL** → `GET https://YOUR_SERVER:8080/extract?url=[encoded_url]`
5. **Get Dictionary Value** for key `video_url`
6. **Get Contents of URL** → `GET [video_url]` (downloads the MP4)
7. **Save to Photo Album** → Recents
8. **Show Notification** → "Video Saved!"

Replace `YOUR_SERVER` with your server's public IP/domain.

### 3. Add to Share Sheet

In the Shortcut settings, enable **Show in Share Sheet** and select **URLs** as the accepted type. Now you can share any Instagram post directly to the shortcut.

## API Reference

### `GET /extract`

| Parameter | Type   | Default | Description                    |
|-----------|--------|---------|--------------------------------|
| `url`     | string | —       | Instagram post/reel URL        |
| `quality` | string | `best`  | `best` or `lowest`             |

**Response:**

```json
{
  "video_url": "https://scontent.cdninstagram.com/…/video.mp4",
  "thumbnail": "https://…/thumbnail.jpg",
  "title": "Post title",
  "uploader": "username",
  "duration": 30,
  "formats_available": 3
}
```

### `GET /health`

Returns `{"status": "ok"}` — use for uptime monitoring.

## Deployment Tips

- **Cloudflare Tunnel** or **Tailscale Funnel**: Expose your local server to your iPhone without port forwarding
- **Railway / Fly.io / Render**: Deploy the Docker image for a free/cheap always-on server
- **HTTPS**: iPhone Shortcuts require HTTPS for `Get Contents of URL` — use a reverse proxy with Let's Encrypt or a tunnel service

## License

MIT
