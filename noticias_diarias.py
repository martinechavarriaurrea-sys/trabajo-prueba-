#!/usr/bin/env python3
"""
Script para recopilar noticias destacadas desde Google Noticias y enviarlas
por correo todos los días a las 7:00 a.m.
"""

# ==============================================================
# 1) IMPORTS Y CONFIGURACIÓN
# ==============================================================
import html
import logging
import os
import re
import smtplib
import time
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Dict, Optional

import feedparser
import schedule

# Configuración general de logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

# Configuración de correo (Gmail)
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = os.getenv("SENDER_EMAIL", "tu_correo@gmail.com")
APP_PASSWORD = os.getenv("APP_PASSWORD", "TU_PASSWORD_DE_APLICACION")
RECIPIENT_EMAIL = "martinechavarriaurrea@gmail.com"

# Temas y feeds de Google Noticias (edición en español)
TOPICS: Dict[str, str] = {
    "Inteligencia Artificial": "https://news.google.com/rss/search?q=inteligencia+artificial&hl=es-419&gl=CO&ceid=CO:es-419",
    "Economía": "https://news.google.com/rss/search?q=econom%C3%ADa&hl=es-419&gl=CO&ceid=CO:es-419",
    "Colombia": "https://news.google.com/rss/search?q=colombia&hl=es-419&gl=CO&ceid=CO:es-419",
    "Internacional": "https://news.google.com/rss/search?q=noticias+internacionales&hl=es-419&gl=CO&ceid=CO:es-419",
    "Deportes": "https://news.google.com/rss/search?q=deportes&hl=es-419&gl=CO&ceid=CO:es-419",
}


# ==============================================================
# 2) FUNCIÓN PARA OBTENER NOTICIAS POR TEMA
# ==============================================================
def _clean_html(raw_text: str) -> str:
    """Limpia etiquetas HTML básicas y entidades para dejar texto legible."""
    if not raw_text:
        return "Sin resumen disponible."

    text = re.sub(r"<[^>]+>", "", raw_text)  # elimina etiquetas HTML
    text = html.unescape(text).strip()  # convierte entidades (&amp;, etc.)
    return text or "Sin resumen disponible."


def get_top_news_by_topic(topic: str, feed_url: str) -> Optional[Dict[str, str]]:
    """
    Obtiene la noticia más relevante de un tema usando su feed RSS.

    Criterio simple de relevancia:
    - Se toma la noticia más reciente del feed (normalmente Google News prioriza
      relevancia y actualidad en las primeras posiciones).
    """
    try:
        parsed_feed = feedparser.parse(feed_url)
        if not parsed_feed.entries:
            logging.warning("No se encontraron noticias para el tema: %s", topic)
            return None

        # Elegimos la primera entrada del feed como principal
        top_entry = parsed_feed.entries[0]

        return {
            "topic": topic,
            "title": top_entry.get("title", "Sin título"),
            "summary": _clean_html(top_entry.get("summary", "")),
            "link": top_entry.get("link", "Sin enlace"),
        }
    except Exception as exc:  # noqa: BLE001
        logging.exception("Error obteniendo noticias para %s: %s", topic, exc)
        return None


def collect_daily_news() -> Dict[str, Dict[str, str]]:
    """Recorre todos los temas y devuelve un diccionario con 1 noticia por categoría."""
    selected_news: Dict[str, Dict[str, str]] = {}

    for topic, feed_url in TOPICS.items():
        news_item = get_top_news_by_topic(topic, feed_url)
        if news_item:
            selected_news[topic] = news_item
        else:
            selected_news[topic] = {
                "topic": topic,
                "title": "No se pudo obtener titular",
                "summary": "No se encontró información para este tema en este momento.",
                "link": "N/A",
            }

    return selected_news


# ==============================================================
# 3) FORMATEO DEL CONTENIDO DEL CORREO
# ==============================================================
def build_email_body(news_by_topic: Dict[str, Dict[str, str]]) -> str:
    """Construye el cuerpo del correo en formato texto plano."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "Resumen diario de noticias destacadas",
        f"Generado: {now_str}",
        "=" * 50,
        "",
    ]

    for topic in TOPICS.keys():
        item = news_by_topic.get(topic, {})
        lines.extend(
            [
                f"TEMA: {topic}",
                f"Titular: {item.get('title', 'Sin título')}",
                f"Resumen: {item.get('summary', 'Sin resumen disponible.')}",
                f"Enlace: {item.get('link', 'Sin enlace')}",
                "-" * 50,
                "",
            ]
        )

    return "\n".join(lines)


# ==============================================================
# 4) ENVÍO DE CORREO ELECTRÓNICO
# ==============================================================
def send_email(subject: str, body: str) -> None:
    """Envía un correo usando SMTP con TLS (Gmail)."""
    message = MIMEMultipart()
    message["From"] = SENDER_EMAIL
    message["To"] = RECIPIENT_EMAIL
    message["Subject"] = subject
    message.attach(MIMEText(body, "plain", "utf-8"))

    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
        server.starttls()
        server.login(SENDER_EMAIL, APP_PASSWORD)
        server.sendmail(SENDER_EMAIL, RECIPIENT_EMAIL, message.as_string())

    logging.info("Correo enviado correctamente a %s", RECIPIENT_EMAIL)


def daily_job() -> None:
    """Tarea principal: recolecta noticias y envía correo."""
    logging.info("Iniciando tarea diaria de noticias...")
    news = collect_daily_news()
    body = build_email_body(news)
    subject = f"Resumen diario de noticias - {datetime.now().strftime('%Y-%m-%d')}"
    send_email(subject=subject, body=body)
    logging.info("Tarea diaria finalizada.")


# ==============================================================
# 5) PROGRAMACIÓN DEL SCRIPT DIARIO
# ==============================================================
def run_scheduler() -> None:
    """
    Programa la ejecución automática a las 07:00 todos los días.

    Nota: este proceso debe mantenerse encendido para que `schedule` funcione.
    Alternativa recomendada en Linux/macOS: usar cron para ejecutar este script
    cada día a las 7:00 a.m. con una línea como:

        0 7 * * * /usr/bin/python3 /ruta/completa/noticias_diarias.py
    """
    schedule.every().day.at("07:00").do(daily_job)
    logging.info("Scheduler iniciado. Esperando ejecución diaria a las 07:00...")

    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    # Si deseas probar inmediatamente, descomenta la siguiente línea:
    # daily_job()

    run_scheduler()
