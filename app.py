"""
maxAI - Gerador de Vídeos a partir de Texto usando IA
Fluxo: Texto -> Linha do Tempo (IA) -> Imagens (Nano Banana / Pollinations) -> Vídeo suave 24-30fps
"""

import os
import re
import json
import time
import uuid
import subprocess
import shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from flask import Flask, render_template, request, jsonify, send_from_directory, url_for
from dotenv import load_dotenv
from PIL import Image
import requests

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'maxai-secret-key-change-me')
app.config['UPLOAD_FOLDER'] = Path('static/outputs')
app.config['UPLOAD_FOLDER'].mkdir(parents=True, exist_ok=True)

# Configurações
FPS = 24
SECONDS_PER_SCENE = 1.2  # duração base de cada cena antes da interpolação
MAX_SCENES = 12
MIN_SCENES = 6

# Chaves de API (opcional - se não tiver, usa fallbacks)
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')
POLLINATIONS_API_KEY = os.getenv('POLLINATIONS_API_KEY', '')  # Remove o rate limit do free tier

# Tenta importar Gemini
genai = None
if GEMINI_API_KEY:
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)
    except Exception as e:
        print(f"[WARN] Gemini não disponível: {e}")
        genai = None


def gerar_linha_do_tempo(prompt: str) -> list[str]:
    """
    Usa IA (Gemini preferencialmente) para criar uma sequência de cenas
    a partir da descrição do vídeo.
    """
    system_prompt = f"""Você é um diretor de cinema especialista em storyboard.
Com base na descrição do usuário, crie uma linha do tempo detalhada de um vídeo curto e realista (4 a 8 segundos de ação principal).

Regras:
- Gere entre {MIN_SCENES} e {MAX_SCENES} cenas em ordem cronológica.
- Cada cena deve ser uma descrição visual curta, objetiva e cinematográfica em português.
- Foque em ações progressivas e realistas (não texto na tela).
- Exemplo de formato de saída (APENAS as descrições separadas por | ):
carro estacionado em rua deserta|fumaça saindo do capo do carro|chamas pequenas começam a surgir no motor|fogo se espalha rapidamente pelo carro|explosão inicial com fogo e fumaça|explosão se expande com detritos voando|bola de fogo grande e intensa|fumaça densa e restos queimando

Descrição do usuário: {prompt}

Responda APENAS com as descrições separadas por | sem numeração, sem explicações extras."""

    # Tenta Gemini
    if genai:
        try:
            model = genai.GenerativeModel('gemini-1.5-flash')
            response = model.generate_content(system_prompt)
            text = response.text.strip()
            cenas = [c.strip() for c in text.split('|') if c.strip()]
            if len(cenas) >= MIN_SCENES:
                return cenas[:MAX_SCENES]
        except Exception as e:
            print(f"[ERRO Gemini timeline]: {e}")

    # Fallback: OpenAI se disponível
    if OPENAI_API_KEY:
        try:
            headers = {
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json"
            }
            data = {
                "model": "gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": "Você é um diretor de cinema. Responda apenas com as cenas separadas por |."},
                    {"role": "user", "content": system_prompt}
                ],
                "temperature": 0.7
            }
            r = requests.post("https://api.openai.com/v1/chat/completions", headers=headers, json=data, timeout=30)
            if r.status_code == 200:
                text = r.json()['choices'][0]['message']['content'].strip()
                cenas = [c.strip() for c in text.split('|') if c.strip()]
                if len(cenas) >= MIN_SCENES:
                    return cenas[:MAX_SCENES]
        except Exception as e:
            print(f"[ERRO OpenAI timeline]: {e}")

    # Fallback inteligente baseado em regras (para funcionar sem chave)
    return gerar_timeline_fallback(prompt)


def gerar_timeline_fallback(prompt: str) -> list[str]:
    """Gera uma timeline razoável sem IA externa, baseada em palavras-chave."""
    prompt_lower = prompt.lower()

    if any(w in prompt_lower for w in ['explod', 'explos', 'bomba', 'estoura']):
        return [
            "carro parado em uma rua deserta ao entardecer",
            "fumaça fina começa a sair debaixo do capô",
            "pequenas chamas aparecem no motor do carro",
            "o fogo se intensifica e se espalha pelo veículo",
            "primeira explosão com bolas de fogo e fumaça",
            "explosão cresce violentamente com detritos voando",
            "bola de fogo massiva envolve completamente o carro",
            "fumaça densa preta sobe enquanto o carro queima em chamas"
        ]
    elif any(w in prompt_lower for w in ['chuva', 'tempestade', 'trovão']):
        return [
            "céu nublado sobre uma cidade",
            "primeiras gotas de chuva caem no asfalto",
            "chuva começa a cair mais forte",
            "tempestade se intensifica com ventos fortes",
            "relâmpagos iluminam o céu escuro",
            "chuva torrencial e trovões",
            "água escorrendo pelas ruas",
            "tempestade no auge com visibilidade baixa"
        ]
    elif any(w in prompt_lower for w in ['pôr do sol', 'por do sol', 'entardecer', 'ocaso']):
        return [
            "sol alto no céu azul",
            "sol começa a descer no horizonte",
            "cores laranja e rosa aparecem no céu",
            "sol tocando a linha do horizonte",
            "céu em tons intensos de laranja e roxo",
            "sol quase desaparecido",
            "crepúsculo com silhuetas",
            "noite chegando com últimas luzes"
        ]
    else:
        # Genérico progressivo
        base = prompt[:80]
        return [
            f"cena inicial: {base} em estado calmo",
            f"começo da ação em {base}",
            f"a ação se intensifica gradualmente",
            f"momento de tensão crescente",
            f"clímax da ação principal",
            f"explosão de energia e movimento",
            f"consequências imediatas da ação",
            f"cena final com rescaldo e atmosfera"
        ]


def gerar_imagem(prompt_cena: str, output_path: Path, index: int, max_retries: int = 3) -> bool:
    """
    Gera uma imagem realista para a cena via Pollinations.ai.
    Com POLLINATIONS_API_KEY o rate limit some e fica muito mais rápido.
    Pronto para trocar por Nano Banana / Gemini Image no futuro.
    """
    full_prompt = (
        f"cinematic photorealistic movie frame, dramatic lighting, "
        f"{prompt_cena}, highly detailed, realistic, 8k, no text, no watermark"
    )

    safe_prompt = requests.utils.quote(full_prompt)
    url = f"https://image.pollinations.ai/prompt/{safe_prompt}?width=1280&height=720&nologo=true&seed={index * 137 + 42}"

    headers = {}
    if POLLINATIONS_API_KEY:
        headers["Authorization"] = f"Bearer {POLLINATIONS_API_KEY}"

    for attempt in range(max_retries):
        try:
            resp = requests.get(url, headers=headers, timeout=90)
            if resp.status_code == 200 and len(resp.content) > 5000:
                with open(output_path, 'wb') as f:
                    f.write(resp.content)
                try:
                    img = Image.open(output_path)
                    img.verify()
                    return True
                except Exception:
                    pass
            elif resp.status_code == 402:
                wait = 15 + attempt * 12
                print(f"[Rate limit imagem {index}] aguardando {wait}s...")
                time.sleep(wait)
            else:
                print(f"[HTTP {resp.status_code} imagem {index}]")
                time.sleep(4)
        except Exception as e:
            print(f"[ERRO imagem {index} tentativa {attempt+1}]: {e}")
            time.sleep(4)

    return False


def criar_video_suave(imagens: list[Path], output_video: Path, fps: int = FPS) -> bool:
    """
    Cria um vídeo suave a partir das imagens chave.
    Estratégia:
    1. Cria um vídeo base com cada imagem durando SECONDS_PER_SCENE
    2. Aplica interpolação de frames (minterpolate) do ffmpeg para suavizar
       e fazer a transição parecer movimento real (não slideshow lento)
    """
    if not imagens:
        return False

    temp_dir = output_video.parent / f"temp_{uuid.uuid4().hex[:8]}"
    temp_dir.mkdir(exist_ok=True)

    try:
        # 1. Cria lista de imagens para o ffmpeg concat
        list_file = temp_dir / "list.txt"
        with open(list_file, 'w') as f:
            for img in imagens:
                # Cada imagem fica por SECONDS_PER_SCENE segundos
                f.write(f"file '{img.absolute()}'\n")
                f.write(f"duration {SECONDS_PER_SCENE}\n")
            # Última imagem precisa ser repetida
            f.write(f"file '{imagens[-1].absolute()}'\n")

        # 2. Gera vídeo intermediário (slideshow)
        intermediate = temp_dir / "intermediate.mp4"
        cmd1 = [
            'ffmpeg', '-y',
            '-f', 'concat',
            '-safe', '0',
            '-i', str(list_file),
            '-vsync', 'vfr',
            '-pix_fmt', 'yuv420p',
            '-c:v', 'libx264',
            '-preset', 'fast',
            '-crf', '18',
            str(intermediate)
        ]
        result1 = subprocess.run(cmd1, capture_output=True, text=True, timeout=120)
        if result1.returncode != 0:
            print(f"[FFMPEG ERRO 1]: {result1.stderr}")
            return False

        # 3. Aplica interpolação de movimento para suavizar (parece vídeo real)
        # minterpolate cria frames intermediários realistas
        cmd2 = [
            'ffmpeg', '-y',
            '-i', str(intermediate),
            '-filter:v', f'minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1',
            '-c:v', 'libx264',
            '-preset', 'medium',
            '-crf', '17',
            '-pix_fmt', 'yuv420p',
            str(output_video)
        ]
        result2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=300)
        if result2.returncode != 0:
            print(f"[FFMPEG ERRO 2 - interpolação]: {result2.stderr}")
            # Fallback: só copia o intermediate se a interpolação falhar
            shutil.copy(intermediate, output_video)
            return True

        return output_video.exists() and output_video.stat().st_size > 1000

    except Exception as e:
        print(f"[ERRO criar_video]: {e}")
        return False
    finally:
        # Limpa temp
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/gerar', methods=['POST'])
def gerar():
    data = request.get_json(force=True) or {}
    prompt = (data.get('prompt') or '').strip()

    if not prompt or len(prompt) < 3:
        return jsonify({'erro': 'Descreva o vídeo que você quer criar (mínimo 3 caracteres).'}), 400

    job_id = str(uuid.uuid4())[:12]
    job_dir = app.config['UPLOAD_FOLDER'] / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    try:
        # 1. Gera a linha do tempo
        cenas = gerar_linha_do_tempo(prompt)
        if not cenas:
            return jsonify({'erro': 'Não foi possível gerar a linha do tempo.'}), 500

        # 2. Gera as imagens
        # Com POLLINATIONS_API_KEY → paralelo (rápido)
        # Sem chave → sequencial + delay (respeita free tier)
        imagens = []
        if POLLINATIONS_API_KEY:
            print("Usando POLLINATIONS_API_KEY → geração paralela")
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = {}
                for i, cena in enumerate(cenas):
                    img_path = job_dir / f"cena_{i:02d}.jpg"
                    futures[executor.submit(gerar_imagem, cena, img_path, i)] = (i, img_path, cena)
                for future in as_completed(futures):
                    i, img_path, cena = futures[future]
                    ok = future.result()
                    if ok:
                        imagens.append((i, img_path, cena)
                    else:
                        print(f"Falha na imagem {i}: {cena}")
        else:
            print("Sem POLLINATIONS_API_KEY → geração sequencial (mais lenta)")
            for i, cena in enumerate(cenas):
                img_path = job_dir / f"cena_{i:02d}.jpg"
                print(f"Gerando imagem {i+1}/{len(cenas)}: {cena[:60]}...")
                ok = gerar_imagem(cena, img_path, i)
                if ok:
                    imagens.append((i, img_path, cena)
                else:
                    print(f"Falha na imagem {i}: {cena}")
                if i < len(cenas) - 1:
                    time.sleep(8)

        # Ordena pelo índice
        imagens.sort(key=lambda x: x[0])
        paths = [p for _, p, _ in imagens]
        cenas_ok = [c for _, _, c in imagens]

        if len(paths) < 3:
            return jsonify({
                'erro': 'Poucas imagens geradas com sucesso. Tente novamente.',
                'cenas_tentadas': cenas
            }), 500

        # 3. Cria o vídeo
        video_path = job_dir / "video_final.mp4"
        sucesso = criar_video_suave(paths, video_path, fps=FPS)

        if not sucesso:
            return jsonify({'erro': 'Falha ao criar o vídeo final.'}), 500

        return jsonify({
            'sucesso': True,
            'job_id': job_id,
            'cenas': cenas_ok,
            'video_url': f'/static/outputs/{job_id}/video_final.mp4',
            'num_cenas': len(cenas_ok),
            'fps': FPS,
            'mensagem': 'Vídeo gerado com sucesso! A interpolação de frames deixa o movimento mais natural.'
        })

    except Exception as e:
        print(f"[ERRO GERAL]: {e}")
        return jsonify({'erro': f'Erro interno: {str(e)}'}), 500


@app.route('/static/outputs/<path:filename>')
def serve_output(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route('/health')
def health():
    return jsonify({
        'status': 'ok',
        'gemini': bool(genai),
        'pollinations_key': bool(POLLINATIONS_API_KEY),
        'ffmpeg': shutil.which('ffmpeg') is not None
    })


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('FLASK_DEBUG', '1') == '1'
    print(f"🚀 maxAI rodando em http://0.0.0.0:{port}")
    print(f"   Gemini: {'✅' if genai else '❌ (usando fallback)'}")
    print(f"   Pollinations Key: {'✅' if POLLINATIONS_API_KEY else '❌ (free tier com limite)'}")
    print(f"   FFmpeg: {'✅' if shutil.which('ffmpeg') else '❌'}")
    app.run(host='0.0.0.0', port=port, debug=debug)
