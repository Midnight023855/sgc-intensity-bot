# SGC Intensity Bot

Esqueleto privado para desarrollar un bot de Telegram que monitoree sismos del Servicio Geológico Colombiano (SGC) y envíe mapas de intensidad **estimada**.

## Estado

Este repositorio es una estructura inicial; todavía **no consulta el feed, calcula intensidades ni envía mensajes**. No se agregaron endpoints inventados ni eventos de prueba. Antes de activar esas funciones, confirma el feed/API oficial del SGC, implementa y documenta un GMPE apropiado para Colombia, y configura las credenciales de Telegram como secretos del repositorio.

Las intensidades calculadas serán resultados de un modelo y **no datos oficiales del SGC**. Deben mostrarse como estimaciones con la metodología y limitaciones indicadas.

## Archivos

- `bot.py`: punto de entrada para consulta del feed, deduplicación y envío a Telegram.
- `intensity.py`: interfaz para el cálculo GMPE de intensidad estimada.
- `renderer.py`: interfaz para generar mapas PNG.
- `requirements.txt`: dependencias Python, por agregar al implementar módulos.
- `processed_events.json`: estado inicial vacío para IDs de eventos procesados.
- `.github/workflows/monitor.yml`: workflow programado cada cinco minutos, que por ahora ejecuta un estado seguro de esqueleto y conserva el archivo de estado mediante caché de Actions.

## Preparación y límites

1. Verifica la fuente oficial del feed/API del SGC y sus condiciones de uso antes de configurar `SGC_FEED_URL`.
2. Implementa validación, deduplicación persistente e idempotencia antes de enviar notificaciones.
3. Implementa el GMPE elegido con referencias, rango de validez y supuestos. No etiquetes sus resultados como mediciones o intensidades oficiales del SGC.
4. Añade dependencias fijadas a `requirements.txt` y crea `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` en **Settings → Secrets and variables → Actions** cuando el envío esté implementado. No guardes credenciales en el código.
5. Habilita GitHub Actions. El evento `schedule` pide una ejecución cada cinco minutos; GitHub puede retrasar o saltarse ejecuciones, así que no es un reloj de tiempo real.

Al completar la implementación, revisa que el estado de deduplicación se guarde de forma fiable entre ejecuciones y prueba el bot sin emitir mensajes falsos antes de activar envíos reales.
