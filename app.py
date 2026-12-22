#!/usr/bin/env python3
"""Destrava English - robô do WhatsApp (API oficial da Meta).

Servidor simples, só com a biblioteca padrão do Python (sem instalar nada).
Recebe as mensagens pelo webhook da Meta e responde com as lições 1 e 2.

Variáveis de ambiente (ficam só no servidor, nunca no chat):
  WHATSAPP_TOKEN        token novo gerado no painel da Meta
  WHATSAPP_PHONE_ID     ID do número (phone number id) do painel
  WHATSAPP_WABA_ID      ID da conta do WhatsApp Business (não é segredo)
  VERIFY_TOKEN          senha de verificação que nós criamos para o webhook
  PORT                  porta do servidor (padrão 8000)

Sem WHATSAPP_TOKEN/WHATSAPP_PHONE_ID, roda em modo teste: imprime as
respostas no terminal em vez de enviar, para conferir a lógica.
"""
import json
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
PHONE_ID = os.environ.get("WHATSAPP_PHONE_ID", "")
WABA_ID = os.environ.get("WHATSAPP_WABA_ID", "")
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
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print("Enviado:", resp.status, flush=True)
    except urllib.error.HTTPError as e:
        print("ERRO AO ENVIAR:", e.code, e.read().decode(errors="replace")[:500], flush=True)
    except Exception as e:
        print("ERRO AO ENVIAR:", repr(e), flush=True)


def assinar_conta():
    """Liga a conta do WhatsApp (WABA) a este app.

    Sem isso, o campo messages pode estar assinado no painel e mesmo
    assim nenhuma mensagem de aluno chega no webhook.
    """
    if not TOKEN or not WABA_ID:
        print("Assinatura da conta: falta WHATSAPP_TOKEN ou WHATSAPP_WABA_ID", flush=True)
        return
    req = urllib.request.Request(
        f"https://graph.facebook.com/v25.0/{WABA_ID}/subscribed_apps",
        data=b"",
        method="POST",
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print("Conta do WhatsApp ligada ao app:", resp.status,
                  resp.read().decode(errors="replace")[:300], flush=True)
    except urllib.error.HTTPError as e:
        print("ERRO AO LIGAR CONTA:", e.code,
              e.read().decode(errors="replace")[:500], flush=True)
    except Exception as e:
        print("ERRO AO LIGAR CONTA:", repr(e), flush=True)


PRIVACIDADE_HTML = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>Destrava English - Privacidade e exclusão de dados</title></head>
<body>
<h1>Destrava English</h1>
<h2>Política de Privacidade</h2>
<p>Escola de inglês para adultos iniciantes, com aulas pelo WhatsApp
e ajuda de inteligência artificial. Coletamos nome, número de WhatsApp
e as mensagens/áudios das lições apenas para enviar lições, corrigir
e acompanhar o progresso, em conversa privada. Nunca vendemos dados
nem enviamos spam. Pagamentos são tratados pelo provedor de pagamento;
não guardamos número de cartão. Não prometemos fluência em prazo
determinado.</p>
<h2>Termos de Serviço</h2>
<p>Teste grátis de 7 dias; depois, plano mensal ou trimestral conforme
a página de vendas. Cancelamento fácil a qualquer momento e reembolso
em até 7 dias após o pagamento, conforme informado na contratação.</p>
<h2>Exclusão de dados do usuário</h2>
<p>Para pedir a exclusão dos seus dados, envie a palavra PARAR na
conversa do WhatsApp da escola ou peça pelo WhatsApp/e-mail de contato
informado na página de vendas. Apagamos nome, número e histórico de
lições em até 30 dias, salvo obrigação legal de retenção.</p>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        caminho = urlparse(self.path).path
        if caminho in ("/", "/privacidade", "/termos", "/exclusao-de-dados"):
            q = parse_qs(urlparse(self.path).query)
            if "hub.challenge" in q:
                if q.get("hub.verify_token", [""])[0] == VERIFY_TOKEN:
                    corpo = q.get("hub.challenge", [""])[0].encode()
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(corpo)
                else:
                    self.send_response(403)
                    self.end_headers()
                return
            corpo = PRIVACIDADE_HTML.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(corpo)
            return
        self.send_response(404)
        self.end_headers()

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def do_POST(self):
        tamanho = int(self.headers.get("Content-Length", 0))
        bruto = self.rfile.read(tamanho)
        print("WEBHOOK RECEBIDO:", bruto[:500], flush=True)
        try:
            corpo = json.loads(bruto or b"{}")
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

    def log_message(self, formato, *args):
        print("HTTP:", formato % args, flush=True)


if __name__ == "__main__":
    modo = "API oficial" if TOKEN and PHONE_ID else "MODO TESTE (só imprime)"
    print(f"Destrava English robô rodando na porta {PORT} - {modo}", flush=True)
    assinar_conta()
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()
