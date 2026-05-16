from flask import Flask, render_template, request, jsonify
import yt_dlp
import os
import threading
from pathlib import Path
import subprocess
import platform
from urllib.parse import urlparse, parse_qs

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv("FLASK_SECRET_KEY", "dev-only-change-me")

class YouTubeDownloader:
    def __init__(self):
        self.download_folder = str(Path.home() / "Downloads" / "YouTube_Videos")
        os.makedirs(self.download_folder, exist_ok=True)
        self.current_progress = {"status": "ready", "percent": 0, "message": "Hazır"}
        
    def clean_youtube_url(self, url):
        """YouTube URL'sinden playlist parametrelerini temizle"""
        try:
            parsed = urlparse(url)
            
            if 'youtube.com' in parsed.netloc or 'youtu.be' in parsed.netloc:
                if 'youtu.be' in parsed.netloc:
                    video_id = parsed.path.lstrip('/')
                    return f"https://www.youtube.com/watch?v={video_id}"
                
                if 'watch' in parsed.path:
                    query_params = parse_qs(parsed.query)
                    if 'v' in query_params:
                        video_id = query_params['v'][0]
                        return f"https://www.youtube.com/watch?v={video_id}"
            
            return url
        except:
            return url
    
    def get_video_info(self, url):
        """Video bilgilerini çek (sadece metadata, indirme yok)"""
        try:
            clean_url = self.clean_youtube_url(url)
            
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': False,
                'noplaylist': True,
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(clean_url, download=False)
                
                # Süreyi formatla
                duration = info.get('duration', 0)
                if duration:
                    minutes, seconds = divmod(duration, 60)
                    duration_str = f"{minutes:02d}:{seconds:02d}"
                else:
                    duration_str = "Bilinmiyor"
                
                # Görüntülenme sayısını formatla  
                view_count = info.get('view_count', 0)
                if view_count:
                    if view_count >= 1000000:
                        view_str = f"{view_count/1000000:.1f}M görüntülenme"
                    elif view_count >= 1000:
                        view_str = f"{view_count/1000:.1f}K görüntülenme"
                    else:
                        view_str = f"{view_count} görüntülenme"
                else:
                    view_str = "Bilinmiyor"
                
                return {
                    "success": True,
                    "title": info.get('title', 'Başlık bulunamadı'),
                    "thumbnail": info.get('thumbnail', ''),
                    "duration": duration_str,
                    "uploader": info.get('uploader', 'Bilinmiyor'),
                    "view_count": view_str,
                    "upload_date": info.get('upload_date', '').replace('-', '/') if info.get('upload_date') else 'Bilinmiyor'
                }
                
        except Exception as e:
            return {
                "success": False, 
                "error": f"Video bilgisi alınamadı: {str(e)}"
            }
        
    def progress_hook(self, d):
        if d['status'] == 'downloading':
            if 'total_bytes' in d:
                percent = (d['downloaded_bytes'] / d['total_bytes']) * 100
                self.current_progress = {
                    "status": "downloading",
                    "percent": round(percent, 1),
                    "message": f"İndiriliyor... {percent:.1f}%"
                }
            elif 'total_bytes_estimate' in d:
                percent = (d['downloaded_bytes'] / d['total_bytes_estimate']) * 100
                self.current_progress = {
                    "status": "downloading", 
                    "percent": round(percent, 1),
                    "message": f"İndiriliyor... ~{percent:.1f}%"
                }
        elif d['status'] == 'finished':
            self.current_progress = {
                "status": "finished",
                "percent": 100,
                "message": "İndirme tamamlandı!"
            }
    
    def get_video_format(self, quality):
        formats = {
            "best": "best[ext=mp4]/best",
            "1080p": "best[height<=1080][ext=mp4]/best[height<=1080]", 
            "720p": "best[height<=720][ext=mp4]/best[height<=720]",
            "480p": "best[height<=480][ext=mp4]/best[height<=480]",
            "360p": "best[height<=360][ext=mp4]/best[height<=360]"
        }
        return formats.get(quality, formats["best"])
    
    def get_audio_format(self, quality):
        formats = {
            "best": "bestaudio[ext=m4a]/bestaudio[ext=mp3]/bestaudio",
            "320": "bestaudio[abr>=320]/bestaudio",
            "256": "bestaudio[abr>=256]/bestaudio", 
            "192": "bestaudio[abr>=192]/bestaudio",
            "128": "bestaudio[abr>=128]/bestaudio"
        }
        return formats.get(quality, formats["best"])
    
    def download_content(self, url, content_type="video", quality="best"):
        try:
            clean_url = self.clean_youtube_url(url)
            
            self.current_progress = {"status": "starting", "percent": 0, "message": "Başlatılıyor..."}
            
            base_opts = {
                'outtmpl': os.path.join(self.download_folder, '%(title)s.%(ext)s'),
                'progress_hooks': [self.progress_hook],
                'noplaylist': True,
                'extract_flat': False,
            }
            
            if content_type == "audio":
                ydl_opts = {
                    **base_opts,
                    'format': self.get_audio_format(quality),
                    'extractaudio': True,
                    'audioformat': 'mp3',
                    'audioquality': '320' if quality == "best" else quality,
                    'postprocessors': [{
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': '320' if quality == "best" else quality,
                    }],
                }
            else:
                ydl_opts = {
                    **base_opts,
                    'format': self.get_video_format(quality),
                    'merge_output_format': 'mp4',
                }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([clean_url])
                
            content_name = "Ses" if content_type == "audio" else "Video"
            return {"success": True, "message": f"{content_name} başarıyla indirildi!"}
            
        except Exception as e:
            self.current_progress = {"status": "error", "percent": 0, "message": f"Hata: {str(e)}"}
            return {"success": False, "message": f"İndirme hatası: {str(e)}"}

downloader = YouTubeDownloader()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/video-info', methods=['POST'])
def get_video_info():
    data = request.json
    url = data.get('url', '').strip()
    
    if not url:
        return jsonify({"success": False, "error": "URL gerekli!"})
    
    # Video bilgilerini al
    info = downloader.get_video_info(url)
    return jsonify(info)

@app.route('/download', methods=['POST'])
def download():
    data = request.json
    url = data.get('url', '').strip()
    content_type = data.get('type', 'video')
    quality = data.get('quality', 'best')
    
    if not url:
        return jsonify({"success": False, "message": "URL gerekli!"})
    
    thread = threading.Thread(target=downloader.download_content, args=(url, content_type, quality))
    thread.daemon = True  
    thread.start()
    
    content_name = "Ses" if content_type == "audio" else "Video"
    return jsonify({"success": True, "message": f"{content_name} indirmesi başlatıldı"})

@app.route('/progress')
def progress():
    return jsonify(downloader.current_progress)

@app.route('/open-folder')
def open_folder():
    try:
        if platform.system() == "Darwin":
            subprocess.run(["open", downloader.download_folder])
        elif platform.system() == "Windows":
            os.startfile(downloader.download_folder)
        else:
            subprocess.run(["xdg-open", downloader.download_folder])
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})

if __name__ == '__main__':
    app.run(debug=True, port=5000)
