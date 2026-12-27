One file per service, in `~/.config/deskbuddy/secrets/`, readable only by their owner (`chmod 600`). Leave out what is not used.

| File | Lines in it | Where they come from |
|---|---|---|
| `brain.env` | `ANTHROPIC_API_KEY=`, and any name used for `api_key` in `brain.others` | console.anthropic.com |
| `phone.env` | `NTFY_TOPIC=` a long random word | make it up; subscribe to it in the ntfy app |
| `mail.env` | `MAIL_PASSWORD=` | an app password of the mail account, not the normal one |
| `calendar.env` | `GOOGLE_CLIENT_ID=`, `GOOGLE_CLIENT_SECRET=`, and private links for `feeds` | Google Cloud console, OAuth client of type "Desktop app" |
| `messages.env` | `MATRIX_TOKEN=` | the Matrix account |
| `media.env` | `JELLYFIN_KEY=`, `YOUTUBE_KEY=` | Jellyfin dashboard; Google Cloud console |
| `mcp.env` | the names used for `token` under `mcp` | that server |
| `agents.env` | `BRIDGE_KEY=` | `openssl rand -hex 24`; the same value on the bridge machine |

Each tool server reads only its own file, and the language model sees none of them.
