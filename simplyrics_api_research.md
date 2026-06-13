# SimpMusic (simplyrics) API Research & Integration Guide

This document provides a comprehensive overview of how to interface with the **simplyrics** (SimpMusic lyrics) API. The analysis is based on the source code of the `lyricsplus` backend service and the `SimpMusicLyricsClient` library retrieved from the `maxrave-dev/core` submodule.

---

## 1. Connection & Live Endpoints

* **Base URL:** `https://api-lyrics.simpmusic.org/v1/`
* **Content Negotiation:**
  * `Accept: application/json`
  * `Content-Type: application/json`
  * `User-Agent: SimpMusicLyrics/1.0`
  * **Supported Compression:** Brotli (`br`), GZIP, and Deflate

---

## 2. API Endpoint Specification

All response payloads are wrapped in a standard `BaseResponse<T>` schema.

```json
{
  "success": true,
  "error": null, 
  "data": { ... } // Generic container containing response payload
}
```

If `success` is `false`, the response contains an `ErrorResponse` object:
```json
{
  "success": false,
  "error": {
    "error": true,
    "code": 429,
    "reason": "Too many requests, please wait before trying again."
  },
  "data": null
}
```

### Endpoints List

#### 1. Retrieve Lyrics by YouTube Video ID
* **HTTP Method:** `GET`
* **Path:** `/v1/{videoId}`
* **Headers:** Default headers
* **Response `data` payload:** List of `LyricsResponse` (see section 4 for schema details)

#### 2. Retrieve Translated Lyrics by Video ID and Language
* **HTTP Method:** `GET`
* **Path:** `/v1/translated/{videoId}/{language}`
* **Path Parameters:**
  * `language`: A 2-letter language code (e.g. `vi`, `es`).
* **Headers:** Default headers
* **Response `data` payload:** `TranslatedLyricsResponse` (see section 4 for schema details)

#### 3. Submit/Insert Lyrics
* **HTTP Method:** `POST`
* **Path:** `/v1/`
* **Headers:** Default headers + Integrity Headers (see section 3)
* **Request Body:** `LyricsBody` (see section 4)
* **Response `data` payload:** `LyricsResponse` containing the created entry

#### 4. Submit/Insert Translated Lyrics
* **HTTP Method:** `POST`
* **Path:** `/v1/translated`
* **Headers:** Default headers + Integrity Headers (see section 3)
* **Request Body:** `TranslatedLyricsBody` (see section 4)
* **Response `data` payload:** `TranslatedLyricsResponse` containing the created entry

#### 5. Vote on Lyrics
* **HTTP Method:** `POST`
* **Path:** `/v1/vote`
* **Headers:** Default headers + Integrity Headers (see section 3)
* **Request Body:** `VoteBody` (see section 4)
* **Response `data` payload:** `LyricsResponse` updated with the new vote score

#### 6. Vote on Translated Lyrics
* **HTTP Method:** `POST`
* **Path:** `/v1/translated/vote`
* **Headers:** Default headers + Integrity Headers (see section 3)
* **Request Body:** `VoteBody` (see section 4)
* **Response `data` payload:** `TranslatedLyricsResponse` updated with the new vote score

---

## 3. HMAC Integrity & Authentication Signature

To prevent unauthorized submissions, spamming, and replay attacks, all modifying requests (`POST`) require two headers:
* `X-Timestamp`: The Unix epoch timestamp of the request in milliseconds.
* `X-HMAC`: A Base64-encoded HMAC-SHA256 signature calculated from the timestamp and the API URI path.

### HMAC Details
* **Algorithm:** HMAC-SHA256
* **Key (Secret):** `"simpmusic-lyrics"`
* **Token TTL:** 300,000 ms (5 minutes)

### Signature Computation
The data to sign is a string concatenation of the millisecond timestamp and the URI path prefix (without the base URL domain or trailing slashes, specifically mapping to `HmacUri` constants).

| Action | API Path | HMAC URI Constant (`uri`) | Data to Sign Pattern |
| :--- | :--- | :--- | :--- |
| **Insert Lyrics** | `/v1` | `/v1` | `"<timestamp>/v1"` |
| **Insert Translated Lyrics** | `/v1/translated` | `/v1/translated` | `"<timestamp>/v1/translated"` |
| **Vote on Lyrics** | `/v1/vote` | `/v1/vote` | `"<timestamp>/v1/vote"` |
| **Vote on Translated Lyrics** | `/v1/translated/vote` | `/v1/translated/vote` | `"<timestamp>/v1/translated/vote"` |

#### Code Implementation Example (Kotlin)
```kotlin
val timestamp = Instant.now().toEpochMilli().toString()
val dataToSign = "$timestamp$uri" // e.g., "1780000000000/v1/vote"

val secretKeySpec = SecretKeySpec("simpmusic-lyrics".toByteArray(), "HmacSHA256")
val mac = Mac.getInstance("HmacSHA256").apply { init(secretKeySpec) }
val signatureBytes = mac.doFinal(dataToSign.toByteArray())
val xHmac = Base64.getEncoder().encodeToString(signatureBytes)
```

---

## 4. Request and Response JSON Schemas

### Request Payloads

#### `LyricsBody`
```json
{
  "videoId": "string",
  "songTitle": "string",
  "artistName": "string",
  "albumName": "string",
  "durationSeconds": 240,
  "plainLyric": "string",
  "syncedLyrics": "string? (null)",
  "richSyncLyrics": "string? (null)",
  "trackType": "string",
  "contributor": "string",
  "contributorEmail": "string"
}
```

#### `TranslatedLyricsBody`
```json
{
  "videoId": "string",
  "translatedLyric": "string (LRC format)",
  "language": "string (2-letter code)",
  "contributor": "string",
  "contributorEmail": "string"
}
```

#### `VoteBody`
```json
{
  "id": "string",
  "vote": 1 // 1 for upvote, 0 for downvote
}
```

### Response Payloads

#### `LyricsResponse`
```json
{
  "id": "string",
  "videoId": "string",
  "songTitle": "string",
  "artistName": "string",
  "albumName": "string",
  "durationSeconds": 240,
  "plainLyric": "string",
  "syncedLyrics": "string?",
  "richSyncLyrics": "string?",
  "trackType": "string?",
  "vote": 0,
  "contributor": "string",
  "contributorEmail": "string"
}
```

#### `TranslatedLyricsResponse`
```json
{
  "id": "string",
  "videoId": "string",
  "translatedLyric": "string (LRC format)",
  "language": "string (2-letter code)",
  "vote": 0,
  "contributor": "string",
  "contributorEmail": "string"
}
```

---

## 5. Lyric Payload Formats and Parsing

### Synced Lyrics (Standard LRC)
* Timing tagged in `[MM:SS.xx]` format.
* Sample parsing regex: `\[(\d{2}):(\d{2})\.(\d{2})\](.+)`

### Rich Sync Lyrics (Word-Level Sync)
* Timing tagged in `[MM:SS.xx]` format for lines, and inner words wrapped with `<MM:SS.xx>` to dictate when individual words start.
* Example: `[00:10.15] <00:10.15>Hello <00:10.85>world`
* Sample parsing regex: `\[(\d{1,2}):(\d{2})\.(\d{2,3})\](.+)`

### TTML (Timed Text Markup Language)
* Standard XML markup where tags identify start and end times for blocks (`<p>`) and words (`<span>`).
* Example:
  ```xml
  <p begin="0:10.150" end="0:12.500">
    <span begin="0:10.150" end="0:10.850">Hello</span>
    <span begin="0:10.850" end="0:12.500">world</span>
  </p>
  ```
