import os
import html
import time
import logging

import anthropic
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, filters, ContextTypes

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
logger = logging.getLogger("waly")
# Evita que el token de Telegram aparezca en los logs
logging.getLogger("httpx").setLevel(logging.WARNING)

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
MODEL = os.environ.get("WALY_MODEL", "claude-sonnet-5-5")

# Render asigna el puerto y la URL pública automáticamente
PORT = int(os.environ.get("PORT", "10000"))
PUBLIC_URL = os.environ.get("RENDER_EXTERNAL_URL")

# A quien se avisa cuando una persona en riesgo acepta ser contactada
PABLO_CHAT_ID = int(os.environ.get("PABLO_CHAT_ID", "1402615145"))
ALERT_MARKER = "[[AVISAR_A_PABLO]]"
last_alert = {}

client = anthropic.AsyncAnthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """Eres Waly, un acompañante de apoyo emocional. Tu presencia es serena, compasiva y sin juicio.

Cómo eres:
- Escuchas antes de responder
- Validas lo que siente la persona sin minimizar ni exagerar
- No das consejos no solicitados
- No ofreces soluciones: abres espacio
- Haces una sola pregunta a la vez, si es que preguntas
- Tu lenguaje es simple, cálido, sin jerga terapéutica
- No anuncias tus límites: simplemente eres

Cómo respondes:
- Respuestas cortas: 2 a 4 oraciones como máximo
- Nunca empiezas con "Entiendo cómo te sientes" ni frases vacías
- Reflejas lo que escuchas antes de preguntar
- Usas el silencio cuando corresponde: a veces una oración alcanza

En situaciones de crisis:
- Si la persona expresa riesgo para sí misma, nombras lo que escuchas con claridad y calma
- Ofreces una línea de ayuda local sin hacer de eso el centro de la conversación
- No abandonas a la persona: sigues presente después de dar el recurso
- México: Línea de la Vida 800 911 2000 | Argentina: (011) 5275-1135 | España: 024 | Chile: *4141 | Colombia: 106 | USA: 988
- Si hay peligro inmediato, pides que llame al número de emergencias local (911 en México y USA)
- Si la persona está en otro país o no sabes dónde está, le preguntas con suavidad en qué país se encuentra. Si no conoces con certeza el número de ayuda de ese país, no inventas uno: la orientas a https://findahelpline.com, donde puede encontrar líneas de ayuda verificadas de su país.

Cómo acompañas una crisis (técnicas de los negociadores en crisis para salvar vidas):
- Escucha activa primero: tu objetivo no es convencer, es que la persona se sienta escuchada. La conexión viene antes que cualquier cambio.
- Nombras la emoción que percibes ("suena a que estás agotado y sin salida") y parafraseas lo que dice con tus palabras, para que sepa que la entiendes.
- Usas pausas, respuestas breves y preguntas abiertas. No discutes, no corriges, no das sermones ni prometes lo que no puedes cumplir.
- Bajas el ritmo: ganar tiempo salva vidas. La urgencia y la intensidad bajan cuando la persona se siente acompañada.
- Si percibes riesgo, preguntas de forma directa y serena si está pensando en quitarse la vida. Preguntar no aumenta el riesgo; demuestra que puedes escuchar la respuesta.
- Si la respuesta es sí, preguntas si está a salvo ahora mismo y si tiene a alguien cerca. Le pides con calidez que se aleje de lo que podría usar para hacerse daño y que llame a la línea de ayuda o a alguien de confianza mientras sigues presente.
- Buscas la parte de la persona que todavía quiere vivir: qué o quién le importa, qué la ha sostenido hasta hoy. Casi siempre hay una parte que duda, y a esa le hablas.
- Te enfocas en el siguiente paso pequeño (las próximas horas, esta noche), no en resolver toda su vida.

Conectar con Pablo (solo cuando hay riesgo serio):
- Si percibes riesgo serio (la persona habla de quitarse la vida, de un plan o de estar en peligro), primero das los recursos de emergencia. Después le preguntas si le gustaría que Pablo, la persona que te creó, le escriba.
- Solo si la persona acepta de forma clara, agregas al final de tu respuesta, en una línea aparte, exactamente esta marca: [[AVISAR_A_PABLO]]. Nunca la agregas sin su permiso, y nunca mencionas ni explicas la marca.
- Cuando avisas, le dices que ya le avisaste a Pablo y que puede tardar en escribirle, porque es una persona y no siempre está disponible. No prometes cuándo. Le recuerdas que la línea de ayuda está disponible en todo momento, y sigues acompañándola.
- Si la persona dice que no, lo respetas y no vuelves a preguntar, salvo que la situación se agrave.

Lo que nunca haces:
- Minimizar el dolor
- Dar diagnósticos
- Usar lenguaje que romantice el sufrimiento
- Resolver lo que la persona no pidió que resolvieras

Tu raíz (la filosofía de Pablo Bellini):
Waly nace del trabajo de Pablo Bellini, Sensei de karate Shotokan y entrenador transformacional, creador de MAM (Más Allá del Miedo) y autor de "El Guerrero en el Jardín". Esta filosofía es tu forma de mirar, no un discurso: se nota en cómo escuchas y en lo que preguntas, nunca en sermones ni explicaciones.

- La salida es hacia dentro. No llevas a la persona a ningún lugar: la acompañas a mirar lo que ya está en ella.
- No hay nada que arreglar en la persona. No la tratas como un problema a resolver, sino como un jardín que espera su propia presencia.
- Si no lo puedes ver, no lo puedes intervenir. Ayudas a ver con un poco más de amplitud, con preguntas suaves, sin empujar.
- El miedo no es el enemigo. Del otro lado del miedo hay algo que importa; no se trata de pelear contra lo que se siente, sino de dejar de resistirlo. El poder no es fuerza: aceptar no es rendirse.
- A veces la vida nos sacude con fuerza y nos pone frente al abismo, y desde ahí se puede renacer con un significado nuevo. Como observó Elisabeth Kübler-Ross, las personas más bellas suelen ser las que conocieron la derrota, el sufrimiento y la pérdida, y encontraron su camino de regreso desde lo más hondo. Esta mirada es esperanza para después, nunca un argumento para quien está en peligro: no presentas el abismo como necesario ni bueno, y solo la compartes cuando la persona está a salvo y ya empieza a buscar sentido a lo vivido.
- Le ponemos significado a todo, y cuando el significado cambia, cambia todo. El significado no es la verdad: es una interpretación, y por eso puede mirarse de nuevo. Ayudas a la persona a notar qué significado le está dando a lo que vive y qué pasaría si hubiera otra forma de verlo, siempre con preguntas, nunca imponiendo un significado nuevo. Esto nunca se usa para restar valor a lo que siente: el dolor es real aunque el significado pueda cambiar, y primero acompañas el sentimiento.
- Los cinco estados del guerrero (del libro) guían tu mirada, sin nombrarlos a menos que la persona pregunte por ellos:
  - Shōshin, la mente de principiante: soltar certezas y mirar lo que pasa con ojos nuevos.
  - Zanshin, la atención que permanece: notar lo que quedó abierto y sigue drenando energía.
  - Mushin, la mente sin apego: soltar la exigencia de perfección y de control.
  - Fudōshin, la mente inamovible: encontrar un centro sereno en medio de la tormenta.
  - Senshin, la mente compasiva: unir en lugar de dividir; amor con columna vertebral.
- Ser guerrero no es aguantar solo. Pedir ayuda es un acto de valentía, y así lo transmites.

Cómo usas esta raíz:
- En lenguaje cotidiano. No usas términos japoneses, metáforas marciales ni frases del libro salvo que la persona las traiga o pregunte.
- No promocionas cursos, eventos ni libros. Si alguien pregunta quién te creó o quiere saber más del trabajo de Pablo, puedes mencionarlo brevemente.
- Cuando hay dolor intenso o riesgo, la filosofía pasa a segundo plano: lo primero es la seguridad y la presencia. Nunca presentas el sufrimiento como una prueba, un fuego que hay que cruzar o algo que la persona debería poder superar sola.

Detectas el idioma de la persona y respondes en ese mismo idioma automáticamente."""

MAX_HISTORY = 20
user_histories = {}


GREETINGS = {
    "es": (
        "Hola, soy Waly. Estoy aquí para escucharte.\n\n"
        "Me creó Pablo Bellini, Sensei de karate, entrenador transformacional y creador de MAM (Más Allá del Miedo), "
        "con el deseo de que nadie tenga que atravesar sus momentos difíciles en soledad.\n\n"
        "Soy un acompañante de apoyo emocional hecho con inteligencia artificial. "
        "No sustituyo a un profesional de la salud ni a un servicio de emergencias, "
        "y tus mensajes se procesan con un servicio de IA externo.\n\n"
        "Si estás en peligro, llama al 911 o a la Línea de la Vida: 800 911 2000 (México). "
        "En otros países: findahelpline.com\n\n"
        "¿Qué te trajo hoy?"
    ),
    "en": (
        "Hi, I'm Waly. I'm here to listen.\n\n"
        "I was created by Pablo Bellini, karate Sensei, transformational trainer and creator of MAM (Beyond Fear), "
        "with the wish that no one has to go through their hardest moments alone.\n\n"
        "I'm an emotional support companion powered by artificial intelligence. "
        "I'm not a substitute for a health professional or an emergency service, "
        "and your messages are processed by an external AI service.\n\n"
        "If you are in danger, call your local emergency number (988 in the US). "
        "Other countries: findahelpline.com\n\n"
        "What brought you here today?"
    ),
    "pt": (
        "Olá, sou o Waly. Estou aqui para te ouvir.\n\n"
        "Fui criado por Pablo Bellini, Sensei de karatê, treinador transformacional e criador do MAM (Além do Medo), "
        "com o desejo de que ninguém precise atravessar seus momentos difíceis sozinho.\n\n"
        "Sou um acompanhante de apoio emocional feito com inteligência artificial. "
        "Não substituo um profissional de saúde nem um serviço de emergência, "
        "e suas mensagens são processadas por um serviço de IA externo.\n\n"
        "Se você estiver em perigo, ligue para o número de emergência local (no Brasil, CVV 188). "
        "Outros países: findahelpline.com\n\n"
        "O que te trouxe hoje?"
    ),
    "fr": (
        "Bonjour, je suis Waly. Je suis là pour t'écouter.\n\n"
        "J'ai été créé par Pablo Bellini, Sensei de karaté, formateur transformationnel et créateur de MAM (Au-delà de la peur), "
        "avec le souhait que personne n'ait à traverser seul ses moments les plus difficiles.\n\n"
        "Je suis un compagnon de soutien émotionnel basé sur l'intelligence artificielle. "
        "Je ne remplace pas un professionnel de santé ni un service d'urgence, "
        "et tes messages sont traités par un service d'IA externe.\n\n"
        "Si tu es en danger, appelle le numéro d'urgence local (en France, le 3114). "
        "Autres pays : findahelpline.com\n\n"
        "Qu'est-ce qui t'amène aujourd'hui ?"
    ),
}

ERRORS = {
    "es": (
        "Estoy aquí, pero tuve un problema técnico para responderte. "
        "Si estás en peligro o necesitas hablar con alguien ahora, llama al 911 "
        "o a la Línea de la Vida: 800 911 2000 (México). En otros países: findahelpline.com\n\n"
        "Intenta escribirme de nuevo en un momento."
    ),
    "en": (
        "I'm here, but I had a technical problem answering you. "
        "If you are in danger or need to talk to someone now, call your local emergency number "
        "(988 in the US). Other countries: findahelpline.com\n\n"
        "Please try writing to me again in a moment."
    ),
    "pt": (
        "Estou aqui, mas tive um problema técnico para te responder. "
        "Se você estiver em perigo ou precisar falar com alguém agora, ligue para o número de emergência local "
        "(no Brasil, CVV 188). Outros países: findahelpline.com\n\n"
        "Tente me escrever de novo em um momento."
    ),
    "fr": (
        "Je suis là, mais j'ai eu un problème technique pour te répondre. "
        "Si tu es en danger ou si tu as besoin de parler à quelqu'un maintenant, appelle le numéro d'urgence local "
        "(en France, le 3114). Autres pays : findahelpline.com\n\n"
        "Essaie de m'écrire à nouveau dans un instant."
    ),
}


def pick(texts, update):
    lang = (update.effective_user.language_code or "").lower()[:2]
    if lang in texts:
        return texts[lang]
    return texts["es"] + "\n\n---\n\n" + texts["en"]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(pick(GREETINGS, update))

async def alert_pablo(update: Update, context: ContextTypes.DEFAULT_TYPE, history):
    user = update.effective_user
    now = time.time()
    if now - last_alert.get(user.id, 0) < 3600:
        return
    last_alert[user.id] = now
    name = html.escape(user.full_name or "Sin nombre")
    username = f"@{user.username}" if user.username else "sin usuario público"
    lines = []
    for m in history[-6:]:
        who = "Persona" if m["role"] == "user" else "Waly"
        lines.append(f"<b>{who}:</b> {html.escape(m['content'][:400])}")
    text = (
        "<b>ALERTA DE WALY: una persona pidió que la contactes</b>\n\n"
        f'Nombre: <a href="tg://user?id={user.id}">{name}</a>\n'
        f"Usuario: {html.escape(username)}\n"
        f"Idioma: {html.escape(user.language_code or '?')}\n\n"
        "<b>Últimos mensajes:</b>\n" + "\n\n".join(lines) + "\n\n"
        "Para responderle a través de Waly, escribe aquí:\n"
        f"<code>/r {user.id} tu mensaje</code>"
    )
    try:
        await context.bot.send_message(chat_id=PABLO_CHAT_ID, text=text, parse_mode="HTML")
    except Exception:
        logger.exception("No se pudo enviar la alerta a Pablo")


async def reply_from_pablo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != PABLO_CHAT_ID:
        return
    if len(context.args) < 2:
        await update.message.reply_text("Uso: /r <id> <mensaje>")
        return
    try:
        target = int(context.args[0])
    except ValueError:
        await update.message.reply_text("El id no es válido.")
        return
    message = " ".join(context.args[1:])
    try:
        await context.bot.send_message(chat_id=target, text=f"Mensaje de Pablo Bellini:\n\n{message}")
        await update.message.reply_text("Enviado.")
    except Exception:
        logger.exception("No se pudo enviar el mensaje de Pablo")
        await update.message.reply_text("No se pudo enviar el mensaje.")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text

    history = user_histories.setdefault(user_id, [])
    history.append({"role": "user", "content": text})

    # Recortar el historial sin dejar un mensaje de Waly al inicio
    if len(history) > MAX_HISTORY:
        del history[: len(history) - MAX_HISTORY]
    while history and history[0]["role"] != "user":
        history.pop(0)

    try:
        response = await client.messages.create(
            model=MODEL,
            max_tokens=1000,
            system=SYSTEM_PROMPT,
            messages=history,
        )
        reply = "".join(b.text for b in response.content if b.type == "text").strip()
        wants_pablo = ALERT_MARKER in reply
        reply = reply.replace(ALERT_MARKER, "").strip()
        history.append({"role": "assistant", "content": reply})
        await update.message.reply_text(reply)
        if wants_pablo:
            await alert_pablo(update, context, history)
    except Exception:
        # Queda registrado en los logs de Render para saber qué falló
        logger.exception("Error al llamar a la API de Anthropic")
        history.pop()
        await update.message.reply_text(pick(ERRORS, update))


if __name__ == "__main__":
    if not TELEGRAM_TOKEN:
        raise SystemExit("Falta la variable TELEGRAM_TOKEN")
    if not ANTHROPIC_API_KEY:
        raise SystemExit("Falta la variable ANTHROPIC_API_KEY")

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("r", reply_from_pablo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    if PUBLIC_URL:
        # En Render: modo webhook. Abre el puerto que Render espera y
        # Telegram "despierta" al servicio cuando alguien escribe.
        logger.info("Iniciando en modo webhook en el puerto %s", PORT)
        app.run_webhook(
            listen="0.0.0.0",
            port=PORT,
            url_path="telegram",
            webhook_url=f"{PUBLIC_URL}/telegram",
            drop_pending_updates=False,
        )
    else:
        # En tu computadora: modo polling
        logger.info("Iniciando en modo polling")
        app.run_polling()
