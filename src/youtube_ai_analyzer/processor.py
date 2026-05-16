import yt_dlp
import uuid
import os
import json
import requests
import time
import subprocess
import argparse
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

class YouTubeAIAnalyzer:
    def __init__(self, model=None):
        load_dotenv()
        self.openrouter_api_key = os.getenv('OPENROUTER_API_KEY')
        if not self.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY is not set")
        self.model = model or os.getenv("OPENROUTER_MODEL", "google/gemini-2.0-flash-exp:free")
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=self.openrouter_api_key,
        )

    def analyze_transcript(self, process_info):
        """Transcript'i AI ile analiz et"""
        # Metadata'dan bilgileri çek
        metadata = process_info.get('metadata', {})
        transcript_result = process_info.get('transcript_result', {})
        
        # Prompt hazırla
        prompt = self._build_analysis_prompt(metadata, transcript_result)
        
        print("🤖 AI analizi başlıyor...")
        try:
            completion = self.client.chat.completions.create(
                extra_headers={
                    "HTTP-Referer": "https://youtube-processor.com",
                    "X-Title": "YouTube Video Analyzer",
                },
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": self._get_system_prompt()
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=4000
            )
            
            ai_analysis = completion.choices[0].message.content
            print("✅ AI analizi tamamlandı!")
            
            return {
                "ai_analysis": ai_analysis,
                "model_used": self.model,
                "prompt_tokens": completion.usage.prompt_tokens if hasattr(completion.usage, 'prompt_tokens') else 0,
                "completion_tokens": completion.usage.completion_tokens if hasattr(completion.usage, 'completion_tokens') else 0,
            }
        except Exception as e:
            print(f"❌ AI analiz hatası: {str(e)}")
            return None

    def _get_system_prompt(self):
        """Sistem prompt'u döndür"""
        return """Sen YouTube videolarını analiz eden uzman bir AI asistanısın.

Görevin:
- Video içeriğini derinlemesine analiz etmek
- Ana konuları ve mesajları çıkarmak  
- Hedef kitleyi belirlemek
- İçerik kategorisini tanımlamak
- Anahtar noktaları özetlemek
- SEO için anahtar kelimeler önermek

MUTLAKA JSON formatında yanıt ver:
{
    "summary": "Video özeti (2-3 cümle)",
    "main_topics": ["konu1", "konu2", "konu3"],
    "category": "video kategorisi",
    "target_audience": "hedef kitle tanımı",
    "key_points": ["nokta1", "nokta2", "nokta3"],
    "sentiment": "positive/negative/neutral",
    "keywords": ["anahtar1", "kelime2", "kelime3"],
    "content_type": "educational/entertainment/review/tutorial/vlog/etc",
    "duration_analysis": "süre ile içerik uyumu değerlendirmesi"
}"""

    def _build_analysis_prompt(self, metadata, transcript_result):
        """Analiz prompt'unu oluştur"""
        # Güvenli veri çekme
        title = metadata.get('title', 'Bilinmiyor')
        channel = metadata.get('channel', 'Bilinmiyor')
        duration = metadata.get('duration', 0)
        view_count = metadata.get('view_count', 0)
        description = metadata.get('description', '')
        transcript_text = transcript_result.get('text', '')
        confidence = transcript_result.get('confidence', 0)
        language_code = transcript_result.get('language_code', 'unknown')
        word_count = transcript_result.get('word_count', 0)
        speakers_count = transcript_result.get('speakers_detected', 1)
        
        # Süreyi dakika:saniye formatına çevir
        minutes = duration // 60
        seconds = duration % 60
        duration_str = f"{minutes}:{seconds:02d}"
        
        prompt = f"""
YouTube Video Analizi İsteği:

=== VIDEO METABİLGİLERİ ===
Başlık: {title}
Kanal: {channel}
Süre: {duration_str} ({duration} saniye)
Görüntülenme: {view_count:,}
Açıklama: {description[:200]}...

=== TRANSCRIPT BİLGİLERİ ===
Dil: {language_code}
Güven Skoru: {confidence:.2f}
Kelime Sayısı: {word_count:,}
Konuşmacı Sayısı: {speakers_count}

=== TRANSCRIPT METNİ ===
{transcript_text}

=== GÖREV ===
Bu YouTube videosunu yukarıdaki bilgilere dayanarak kapsamlı bir şekilde analiz et ve JSON formatında yanıt ver.
"""
        return prompt

class YouTubeProcessor:
    def __init__(self, output_dir="youtube_processor", model=None, skip_ai=False, keep_audio=True):
        # Environment variables yükle
        load_dotenv()
        self.assembly_api_key = os.getenv('ASSEMBLY_API_KEY')
        
        if not self.assembly_api_key:
            raise ValueError("ASSEMBLY_API_KEY is not set")
        
        # AI Analyzer ekle
        try:
            self.ai_analyzer = None if skip_ai else YouTubeAIAnalyzer(model=model)
        except ValueError as e:
            print(f"AI analyzer disabled: {e}")
            self.ai_analyzer = None
        self.keep_audio = keep_audio
        
        # Çalışma dizinleri oluştur
        self.base_dir = Path(output_dir)
        self.audio_dir = self.base_dir / "audio"
        self.metadata_dir = self.base_dir / "metadata"
        self.transcript_dir = self.base_dir / "transcripts"
        self.analysis_dir = self.base_dir / "ai_analysis"  # Yeni dizin
        
        # Dizinleri oluştur
        self.base_dir.mkdir(exist_ok=True)
        self.audio_dir.mkdir(exist_ok=True)
        self.metadata_dir.mkdir(exist_ok=True)
        self.transcript_dir.mkdir(exist_ok=True)
        self.analysis_dir.mkdir(exist_ok=True)
    
    def process_youtube_url(self, url):
        # Unique ID oluştur
        process_id = str(uuid.uuid4())[:8]
        print(f"🆔 Process ID: {process_id}")
        
        # Dosya yolları
        metadata_file = self.metadata_dir / f"{process_id}_metadata.json"
        audio_file = self.audio_dir / f"{process_id}.mp3"
        transcript_file = self.transcript_dir / f"{process_id}_transcript.json"
        analysis_file = self.analysis_dir / f"{process_id}_analysis.json"  # Yeni dosya
        
        try:
            # 1. YouTube video bilgilerini çek
            print("📋 Video bilgileri çekiliyor...")
            metadata = self._extract_metadata(url)
            
            # 2. MP3 indir
            print("🎵 MP3 indiriliyor...")
            self._download_audio(url, str(audio_file))
            
            # 3. AssemblyAI ile transcribe et
            print("🎤 Transcription başlıyor...")
            transcript_result = self._transcribe_with_assembly(str(audio_file))
            
            # Process bilgilerini kaydet
            process_info = {
                "process_id": process_id,
                "url": url,
                "metadata": metadata,
                "audio_file": str(audio_file),
                "metadata_file": str(metadata_file),
                "transcript_file": str(transcript_file),
                "analysis_file": str(analysis_file),  # Yeni alan
                "transcript_result": transcript_result,
                "created_at": datetime.now().isoformat(),
                "status": "transcribed"
            }
            
            # 4. AI Analizi
            ai_result = None
            if self.ai_analyzer:
                ai_result = self.ai_analyzer.analyze_transcript(process_info)
                if ai_result:
                    process_info["ai_analysis"] = ai_result
                    process_info["status"] = "analyzed"
                    # AI analizi ayrı dosyaya kaydet
                    with open(analysis_file, 'w', encoding='utf-8') as f:
                        json.dump(ai_result, f, indent=2, ensure_ascii=False)
            
            # Metadata'yı dosyaya kaydet
            with open(metadata_file, 'w', encoding='utf-8') as f:
                json.dump(process_info, f, indent=2, ensure_ascii=False)
            
            # Transcript'i ayrı dosyaya kaydet
            with open(transcript_file, 'w', encoding='utf-8') as f:
                json.dump(transcript_result, f, indent=2, ensure_ascii=False)

            if not self.keep_audio and audio_file.exists():
                audio_file.unlink()
                process_info["audio_file"] = None
            
            print(f"✅ İşlem tamamlandı! Process ID: {process_id}")
            return process_info
            
        except Exception as e:
            print(f"Error: {str(e)}")
            return None
    
    def _transcribe_with_assembly(self, audio_file_path):
        """AssemblyAI ile gelişmiş transcription"""
        
        # 1. Dosyayı AssemblyAI'e upload et
        print("📤 Ses dosyası upload ediliyor...")
        upload_url = self._upload_to_assembly(audio_file_path)
        
        # 2. Transcription parametreleri (ses temizleme filtreleri dahil)
        transcript_request = {
            "audio_url": upload_url,
            # Gelişmiş özellikler
            "speaker_labels": True,        # Konuşmacı ayırma
            "auto_chapters": False,        # Otomatik bölümleme
            "filter_profanity": False,     # Küfür filtresi (istemiyoruz)
            "format_text": True,          # Metin formatla
            "punctuate": True,            # Noktalama ekle
            "dual_channel": False,        # Tek kanal
            # Ses kalitesi ve filtreler
            "speech_model": "nano",       # En iyi model
            "language_detection": True,   # Dil algılama
            # Gürültü ve müzik filtresi
            "audio_start_from": 0,       # Baştan itibaren
            "audio_end_at": None,        # Sonuna kadar
        }
        
        # 3. Transcription job başlat
        print("🔄 Transcription job başlatılıyor...")
        response = requests.post(
            "https://api.assemblyai.com/v2/transcript",
            headers={"authorization": self.assembly_api_key},
            json=transcript_request
        )
        response.raise_for_status()
        
        transcript_id = response.json()["id"]
        print(f"📋 Transcript ID: {transcript_id}")
        
        # 4. İşlem tamamlanana kadar bekle
        print("⏳ Transcription işleniyor...")
        while True:
            response = requests.get(
                f"https://api.assemblyai.com/v2/transcript/{transcript_id}",
                headers={"authorization": self.assembly_api_key}
            )
            response.raise_for_status()
            
            result = response.json()
            status = result["status"]
            
            if status == "completed":
                print("✅ Transcription tamamlandı!")
                # Sadece önemli bilgileri döndür
                return self._clean_transcript_result(result)
            elif status == "error":
                raise Exception(f"Transcription hatası: {result.get('error', 'Bilinmeyen hata')}")
            else:
                print(f"⏳ Durum: {status}")
                time.sleep(3)  # 3 saniye bekle

    def _clean_transcript_result(self, full_result):
        """AssemblyAI sonucundan sadece önemli bilgileri al"""
        # Konuşmacı bilgilerini düzenle (eğer varsa)
        speakers_info = {}
        if full_result.get('utterances'):
            for utterance in full_result['utterances']:
                speaker = utterance.get('speaker', 'A')
                if speaker not in speakers_info:
                    speakers_info[speaker] = {
                        'start_time': utterance.get('start', 0),
                        'confidence': utterance.get('confidence', 0)
                    }

        # Temizlenmiş sonuç (sample_words kaldırıldı)
        cleaned_result = {
            "transcript_id": full_result.get("id"),
            "status": full_result.get("status"),
            "language_code": full_result.get("language_code", "unknown"),
            "language_confidence": full_result.get("language_confidence", 0),
            "audio_duration": full_result.get("audio_duration", 0),
            "confidence": full_result.get("confidence", 0),
            "text": full_result.get("text", ""),
            "word_count": len(full_result.get("text", "").split()),
            "speakers_detected": len(speakers_info) if speakers_info else 1,
            "speakers_info": speakers_info,
            "processing_time": full_result.get("audio_duration", 0),
        }
        
        return cleaned_result

    def _download_audio(self, url, output_path):
        """YouTube videosunu optimize edilmiş MP3 olarak indir"""
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': output_path.replace('.mp3', '.%(ext)s'),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '64',  # 64kbps transcription için yeterli
            }],
            'quiet': True,
            'no_warnings': True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        # İndirme sonrası FFmpeg ile optimize et
        if os.path.exists(output_path):
            print("🔧 Ses dosyası transcription için optimize ediliyor...")
            self._optimize_for_transcription(output_path)

    def _optimize_for_transcription(self, audio_file):
        """Transcription için ses dosyasını optimize et"""
        import subprocess
        import json
        
        # Orijinal dosya boyutu
        original_size = os.path.getsize(audio_file) / (1024 * 1024)
        print(f"📁 Orijinal boyut: {original_size:.2f} MB")
        
        # Dosya bilgilerini kontrol et
        try:
            info_cmd = ['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_format', '-show_streams', audio_file]
            result = subprocess.run(info_cmd, capture_output=True, text=True, check=True)
            file_info = json.loads(result.stdout)
            
            if 'streams' in file_info and file_info['streams']:
                stream = file_info['streams'][0]
                current_sample_rate = int(stream.get('sample_rate', 0))
                current_channels = int(stream.get('channels', 0))
                current_bitrate = stream.get('bit_rate', 'unknown')
                print(f"🔍 Mevcut: {current_sample_rate}Hz, {current_channels} kanal, {current_bitrate} bit/s")
                
                # Zaten optimize edilmiş mi kontrol et
                if (current_sample_rate == 16000 and current_channels == 1):
                    print("✅ Dosya zaten optimize edilmiş, atlanıyor")
                    return
                    
        except Exception as e:
            print(f"⚠️ Dosya bilgisi alınamadı: {e}")
            print("🔧 Optimizasyona devam ediliyor...")
        
        temp_file = audio_file.replace('.mp3', '_optimized.mp3')
        ffmpeg_cmd = [
            'ffmpeg', '-i', audio_file,
            '-ar', '16000',      # Sample rate 16kHz
            '-ac', '1',          # Mono
            '-ab', '64k',        # Bitrate 64kbps
            '-af', 'highpass=f=80,lowpass=f=8000',  # İnsan ses frekans bandı
            '-y',                # Overwrite
            temp_file
        ]
        
        try:
            print("🔧 FFmpeg optimizasyon çalışıyor...")
            # FFmpeg çalıştır ve çıktıyı yakala
            result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, check=True)
            
            # Temp dosya oluştu mu kontrol et
            if not os.path.exists(temp_file):
                print("❌ Optimize edilmiş dosya oluşturulamadı")
                return
                
            # Boyut kontrolü
            new_size = os.path.getsize(temp_file) / (1024 * 1024)
            print(f"📁 Yeni dosya boyutu: {new_size:.2f} MB")
            
            # Orijinali sil, optimize edileni rename et
            os.remove(audio_file)
            os.rename(temp_file, audio_file)
            
            # Düzgün yüzde hesaplama
            if original_size > 0:
                reduction_percent = ((original_size - new_size) / original_size) * 100
                if reduction_percent > 0:
                    print(f"✅ Optimizasyon tamamlandı: {original_size:.2f} MB → {new_size:.2f} MB (-%{reduction_percent:.0f})")
                else:
                    print(f"✅ Optimizasyon tamamlandı: {original_size:.2f} MB → {new_size:.2f} MB (boyut artışı)")
            else:
                print(f"✅ Optimizasyon tamamlandı: {original_size:.2f} MB → {new_size:.2f} MB")
                
        except subprocess.CalledProcessError as e:
            print(f"❌ FFmpeg optimizasyon başarısız!")
            print(f"Hata: {e}")
            if e.stderr:
                print(f"FFmpeg hatası: {e.stderr}")
            # Temp dosyayı temizle
            if os.path.exists(temp_file):
                os.remove(temp_file)
            print("📁 Orijinal dosya korundu")
        except FileNotFoundError:
            print("⚠️ FFmpeg bulunamadı, optimizasyon atlanıyor")
            print("💡 FFmpeg kurmak için: https://ffmpeg.org/download.html")

    def _upload_to_assembly(self, audio_file_path):
        """Ses dosyasını AssemblyAI'e upload et"""
        # Dosya boyutunu kontrol et
        file_size = os.path.getsize(audio_file_path)
        file_size_mb = file_size / (1024 * 1024)
        print(f"📤 Upload başlıyor... Dosya boyutu: {file_size_mb:.2f} MB")

        with open(audio_file_path, "rb") as f:
            response = requests.post(
                "https://api.assemblyai.com/v2/upload",
                headers={"authorization": self.assembly_api_key},
                files={"audio": f}
            )

        response.raise_for_status()
        upload_url = response.json()["upload_url"]
        print(f"✅ Upload tamamlandı!")
        return upload_url

    def _extract_metadata(self, url):
        """YouTube video metadata'sını çek"""
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            return {
                "title": info.get('title', ''),
                "channel": info.get('uploader', ''),
                "channel_id": info.get('uploader_id', ''),
                "description": info.get('description', '')[:500] + "..." if info.get('description', '') else '',
                "duration": info.get('duration', 0),
                "view_count": info.get('view_count', 0),
                "upload_date": info.get('upload_date', ''),
                "video_id": info.get('id', ''),
                "thumbnail": info.get('thumbnail', ''),
            }

def parse_args():
    parser = argparse.ArgumentParser(
        description="Download YouTube audio, transcribe it with AssemblyAI, and generate AI analysis with OpenRouter."
    )
    parser.add_argument("url", help="YouTube video URL")
    parser.add_argument("--output-dir", default="youtube_processor", help="Directory for generated audio, transcripts, and analysis")
    parser.add_argument("--model", default=None, help="OpenRouter model id")
    parser.add_argument("--skip-ai", action="store_true", help="Only download/transcribe; skip OpenRouter analysis")
    parser.add_argument("--delete-audio", action="store_true", help="Delete downloaded MP3 after transcript generation")
    return parser.parse_args()


def main():
    args = parse_args()
    processor = YouTubeProcessor(
        output_dir=args.output_dir,
        model=args.model,
        skip_ai=args.skip_ai,
        keep_audio=not args.delete_audio,
    )
    result = processor.process_youtube_url(args.url)
    if not result:
        return 1

    print("\nOutput files:")
    print(f"- Metadata: {result.get('metadata_file')}")
    print(f"- Transcript: {result.get('transcript_file')}")
    if result.get("ai_analysis"):
        print(f"- AI analysis: {result.get('analysis_file')}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
