from flask import Flask, request, jsonify, render_template, send_file
import yt_dlp
import os
import shutil
import tempfile
import re

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/get_qualities', methods=['POST'])
def get_qualities():
    data = request.json
    video_url = data.get('url')

    if not video_url:
        return jsonify({'success': False, 'error': 'No URL provided.'})

    try:
        ydl_opts = {
            'listformats': True,
            'skip_download': True,
            'no_warnings': True,
            'ignoreerrors': True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info_dict = ydl.extract_info(video_url, download=False)
            formats = info_dict.get('formats', [])
            
            video_formats_list = []
            audio_formats = []
            
            for f in formats:
                if f.get('vcodec') != 'none' and f.get('height') is not None and f.get('ext') == 'mp4':
                    video_formats_list.append({
                        'quality': f"{f.get('height')}p",
                        'format_id': f.get('format_id')
                    })
                elif f.get('ext') == 'm4a' and f.get('vcodec') == 'none' and f.get('acodec') != 'none':
                    audio_formats.append({
                        'quality': f.get('format_note'),
                        'format_id': f.get('format_id')
                    })
            
            unique_video_formats = {v['quality']: v for v in video_formats_list}.values()
            sorted_video_formats = sorted(unique_video_formats, key=lambda x: int(re.sub('[^0-9]', '', x['quality'])) if re.sub('[^0-9]', '', x['quality']) else 0, reverse=True)
            
            best_audio = max(audio_formats, key=lambda x: int(''.join(filter(str.isdigit, x['quality'])))) if audio_formats else None

            return jsonify({'success': True, 'video_formats': sorted_video_formats, 'best_audio_format_id': best_audio['format_id'] if best_audio else None, 'title': info_dict.get('title')})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/download', methods=['POST'])
def download():
    data = request.json
    video_url = data.get('url')
    video_format_id = data.get('video_format_id')
    audio_format_id = data.get('audio_format_id')

    if not video_url or not video_format_id:
        return jsonify({'success': False, 'error': 'Invalid download request.'})

    temp_dir = tempfile.mkdtemp()
    
    try:
        # لا حاجة لتحديد مسار FFmpeg، فـ Cloud Run ستجده تلقائيًا
        
        if audio_format_id:
            ydl_opts = {
                'format': f"{video_format_id}+{audio_format_id}",
                'outtmpl': os.path.join(temp_dir, '%(title)s.%(ext)s'),
                'postprocessors': [{
                    'key': 'FFmpegMerger',
                }],
                'no_warnings': True,
                'ignoreerrors': True,
                'cachedir': False
            }
        else:
            ydl_opts = {
                'format': f"{video_format_id}",
                'outtmpl': os.path.join(temp_dir, '%(title)s.%(ext)s'),
                'no_warnings': True,
                'ignoreerrors': True,
                'cachedir': False
            }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info_dict = ydl.extract_info(video_url, download=True)
            output_path = ydl.prepare_filename(info_dict)
            
            return send_file(output_path, as_attachment=True, download_name=f"{info_dict.get('title')}.mp4")

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
            
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=int(os.environ.get("PORT", 8080)))