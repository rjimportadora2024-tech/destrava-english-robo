#!/usr/bin/env python3
"""Destrava English - robô do WhatsApp (API oficial da Meta).

Servidor simples, só com a biblioteca padrão do Python (sem instalar nada).
Recebe as mensagens pelo webhook da Meta e responde com as lições 1 e 2.

Variáveis de ambiente (ficam só no servidor, nunca no chat):
  WHATSAPP_TOKEN        token novo gerado no painel da Meta
  WHATSAPP_PHONE_ID     ID do número (phone number id) do painel
  VERIFY_TOKEN          senha de verificação que nós criamos para o webhook
  PORT                  porta do servidor (padrão 8000)

Sem WHATSAPP_TOKEN/WHATSAPP_PHONE_ID, roda em modo teste: imprime as
respostas no terminal em vez de enviar, para conferir a lógica.
"""
import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
PHONE_ID = os.environ.get("WHATSAPP_PHONE_ID", "")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "destrava-english-verificacao")
PORT = int(os.environ.get("PORT", "8000"))

# Estado simples por aluno: {numero: {"licao": 1, "parado": False}}
ALUNOS = {}

BOAS_VINDAS = (
    "Olá! Bem-vindo(a) à Destrava English 👋\n"
    "Aqui você aprende inglês pelo WhatsApp, um pouquinho por dia, "
    "sem vergonha de errar. Os primeiros 7 dias são grátis.\n\n"
    "Lição 1 de hoje:\n"
    "My name is ... (Meu nome é ...)\n"
    "I am happy today. (Estou feliz hoje.)\n\n"
    "Escreve aqui as duas frases com o seu nome, do seu jeito. "
    "Eu corrijo com carinho. Se quiser parar, manda PARAR."
)

LICOES = {
    1: (
        "Muito bem! 👏\n"
        "Repara: é \"I am\" (eu sou/estou), não \"I is\".\n\n"
        "Lição 2:\n"
        "Where are you from? (De onde você é?)\n"
        "I am from Brazil. (Eu sou do Brasil.)\n"
        "I want to learn English. (Eu quero aprender inglês.)\n\n"
        "Escreve as frases de resposta aqui."
    ),
    2: (
        "Isso aí! Você completou a lição 2 🎉\n"
        "Amanhã chega a lição 3, no mesmo horário.\n"
        "Continua praticando em voz alta: "
        "\"I am from Brazil. I want to learn English.\""
    ),
}


def resposta_para(numero, texto):
    """Decide a resposta do robô para uma mensagem do aluno."""
    aluno = ALUNOS.setdefault(numero, {"licao": 0, "parado": False})
    t = (texto or "").strip().lower()

    if t == "parar":
        aluno["parado"] = True
        return "Tudo bem, parei as lições. Quando quiser voltar, manda OI. 💙"
    if aluno["parado"]:
        if t in ("oi", "olá", "ola", "voltar"):
            aluno["parado"] = False
            aluno["licao"] = 1
            return BOAS_VINDAS
        return None
    if any(p in t for p in ("pagamento", "pagar", "preço", "preco", "valor", "ajuda")):
        return ("Vou chamar o Ivanilson para te atender pessoalmente. "
                "Ele responde por aqui mesmo, tá? 🙏")
    if aluno["licao"] == 0:
        aluno["licao"] = 1
        return BOAS_VINDAS
    if aluno["licao"] in LICOES:
        texto_resposta = LICOES[aluno["licao"]]
        aluno["licao"] += 1
        return texto_resposta
    return ("Recebi! Amanhã chega a próxima lição. "
            "Pratica as frases de hoje em voz alta. 💪")


def enviar(numero, texto):
    """Envia a resposta pela API oficial, ou imprime em modo teste."""
    if not TOKEN or not PHONE_ID:
        print(f"[MODO TESTE] Para {numero}:\n{texto}\n")
        return
    dados = json.dumps({
        "messaging_product": "whatsapp",
        "to": numero,
        "type": "text",
        "text": {"body": texto},
    }).encode()
    req = urllib.request.Request(
        f"https://graph.facebook.com/v25.0/{PHONE_ID}/messages",
        data=dados,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        print("Enviado:", resp.status)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Verificação do webhook que a Meta faz ao ligar o endereço.
        q = parse_qs(urlparse(self.path).query)
        if q.get("hub.verify_token", [""])[0] == VERIFY_TOKEN:
            corpo = q.get("hub.challenge", [""])[0].encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(corpo)
        else:
            self.send_response(403)
            self.end_headers()

    def do_POST(self):
        tamanho = int(self.headers.get("Content-Length", 0))
        try:
            corpo = json.loads(self.rfile.read(tamanho) or b"{}")
        except json.JSONDecodeError:
            corpo = {}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")
        for entrada in corpo.get("entry", []):
            for mudanca in entrada.get("changes", []):
                valor = mudanca.get("value", {})
                for msg in valor.get("messages", []):
                    numero = msg.get("from", "")
                    texto = msg.get("text", {}).get("body", "")
                    if numero:
                        resposta = resposta_para(numero, texto)
                        if resposta:
                            enviar(numero, resposta)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    modo = "API oficial" if TOKEN and PHONE_ID else "MODO TESTE (só imprime)"
    print(f"Destrava English robô rodando na porta {PORT} - {modo}")
    HTTPServer(("", PORT), Handler).serve_forever()
