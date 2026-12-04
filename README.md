# maxAI 🎬

**Texto → Linha do Tempo (IA) → Imagens cinematográficas → Vídeo realista 24fps**

maxAI transforma uma simples descrição em texto em um vídeo curto com movimento fluido, usando:

1. **IA de linguagem** para criar uma linha do tempo detalhada de cenas
2. **Geração de imagens** (Pollinations.ai por padrão + suporte a Nano Banana / Gemini Image)
3. **Interpolação de frames** com FFmpeg (`minterpolate`) para que o resultado **não** seja um slideshow lento, e sim um vídeo com transições e movimento mais naturais (24 fps)

---

## ✨ Exemplo de fluxo

**Entrada:**
> um carro explodindo

**Linha do tempo gerada (exemplo):**
- carro parado em uma rua deserta ao entardecer
- fumaça fina começa a sair debaixo do capô
- pequenas chamas aparecem no motor do carro
- o fogo se intensifica e se espalha pelo veículo
- primeira explosão com bolas de fogo e fumaça
- explosão cresce violentamente com detritos voando
- bola de fogo massiva envolve completamente o carro
- fumaça densa preta sobe enquanto o carro queima em chamas

**Saída:** vídeo MP4 em 24fps com interpolação de movimento.

---

## 🚀 Como rodar

### 1. Requisitos
- Python 3.10+
- FFmpeg instalado no sistema (`sudo apt install ffmpeg` no Ubuntu/Debian)

### 2. Instalação

```bash
git clone https://github.com/Nexus-Products-ofc/maxAI.git
cd maxAI
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. (Opcional) Chaves de API para melhor qualidade

Crie um arquivo `.env`:

```env
GEMINI_API_KEY=sua_chave_aqui          # Recomendado para timeline de alta qualidade
OPENAI_API_KEY=sua_chave_aqui          # Alternativa para timeline
SECRET_KEY=qualquer-string-aleatoria
```

- Sem chave de LLM → o app usa um **fallback inteligente** baseado em palavras-chave (já funciona bem para explosões, tempestades, etc.).
- Imagens usam **Pollinations.ai** (gratuito, sem chave). Em versões futuras será possível apontar para Nano Banana / Gemini Image Generation.

### 4. Rodar

```bash
python app.py
```

Acesse: http://localhost:5000

---

## 🛠️ Arquitetura

```
Texto do usuário
      ↓
gerar_linha_do_tempo()  →  Gemini / OpenAI / Fallback
      ↓
Lista de cenas (6-12)
      ↓
gerar_imagem()   →  Pollinations (Nano Banana ready)
      ↓
Lista de imagens JPG
      ↓
criar_video_suave()
   ├── concat (cada cena ~1.2s)
   └── minterpolate (ffmpeg) → 24fps fluido
      ↓
video_final.mp4
```

---

## ⚠️ Observações importantes

- O vídeo **não** é um slideshow lento de imagens com texto. A interpolação de frames (`minterpolate` do FFmpeg com motion compensation) cria frames intermediários para dar sensação de movimento contínuo.
- Qualidade das imagens depende do modelo usado (Pollinations é bom para demos; Nano Banana / modelos pagos são superiores).
- Tempo médio de geração: 30–90 segundos dependendo do número de cenas e da velocidade da internet.
- Ideal para vídeos curtos (4–12 segundos de ação).

---

## 📁 Estrutura

```
maxAI/
├── app.py                 # Backend Flask completo
├── requirements.txt
├── templates/
│   └── index.html         # Interface moderna
├── static/
│   └── outputs/           # Vídeos e imagens gerados
└── README.md
```

---

## 🔮 Roadmap

- [ ] Integração nativa com Nano Banana / Gemini Image Generation
- [ ] Suporte a voz / narração
- [ ] Controle de duração e estilo visual
- [ ] Fila de jobs + progresso em tempo real (WebSocket)
- [ ] Deploy fácil (Docker + Railway / Render)

---

Feito com ❤️ por **Nexus-Products-ofc**  
Licença: MIT
