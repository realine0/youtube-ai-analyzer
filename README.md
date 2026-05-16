# YouTube AI Analyzer

YouTube AI Analyzer is a content intelligence pipeline for turning YouTube videos into structured research data. It extracts video metadata with `yt-dlp`, downloads and optimizes audio with FFmpeg, transcribes speech with AssemblyAI, and generates SEO-ready content analysis through OpenRouter-compatible AI models.

Use it for creator research, competitor analysis, content strategy, transcript summarization, keyword extraction, and building searchable datasets from video content.

## Features

- Extract YouTube metadata: title, channel, duration, views, thumbnail, upload date
- Download best available audio with `yt-dlp`
- Optimize audio for transcription with FFmpeg
- Transcribe video audio using AssemblyAI
- Generate structured AI analysis with OpenRouter
- Save metadata, transcript, and analysis as JSON
- Optional audio cleanup after transcription
- Includes a small Flask downloader UI under `tools/downloader_ui`
- Includes sanitized demo output under `examples/`

## Example Output

See:

```text
examples/sample_analysis.json
```

The demo shows the final shape of a completed video analysis without shipping private API keys, raw generated audio, or customer-specific output.

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Install FFmpeg:

```bash
brew install ffmpeg
```

Create your local `.env`:

```bash
cp .env.example .env
```

Required variables:

```text
ASSEMBLY_API_KEY=your_assemblyai_api_key_here
OPENROUTER_API_KEY=your_openrouter_api_key_here
OPENROUTER_MODEL=google/gemini-2.0-flash-exp:free
```

## Usage

Analyze a YouTube video:

```bash
youtube-ai-analyzer "https://www.youtube.com/watch?v=VIDEO_ID"
```

Use a custom output directory:

```bash
youtube-ai-analyzer "https://www.youtube.com/watch?v=VIDEO_ID" --output-dir runs/video-analysis
```

Skip AI analysis and only generate transcript output:

```bash
youtube-ai-analyzer "https://www.youtube.com/watch?v=VIDEO_ID" --skip-ai
```

Delete downloaded audio after transcription:

```bash
youtube-ai-analyzer "https://www.youtube.com/watch?v=VIDEO_ID" --delete-audio
```

Use another OpenRouter model:

```bash
youtube-ai-analyzer "https://www.youtube.com/watch?v=VIDEO_ID" --model openai/gpt-4o-mini
```

## Output Structure

```text
youtube_processor/
  audio/
  metadata/
  transcripts/
  ai_analysis/
```

Runtime output is ignored by Git so large MP3 files and private analysis runs do not end up in commits.

## Downloader UI

The optional Flask downloader UI can preview YouTube metadata and download video or audio into your local Downloads folder.

```bash
python tools/downloader_ui/app.py
```

Then open:

```text
http://localhost:5000
```

## Notes

This project is intended for research, analysis, and automation workflows where you have the right to process the content. Respect YouTube, AssemblyAI, OpenRouter, and content-owner terms when using it.

## License

MIT
