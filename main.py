import asyncio
import time
import discord
from discord.ext import commands

# --- НАСТРОЙКИ ---
USER_TOKEN = (
    "MTU3ODM3OTg2Nzg1NzIyMzg1MQ."
    "GEJcKD."
    "kyMNwrb5hncDncEIKIbq9sxRBkLwGnjZciPM64"
)
OWNER_ID = 1567886661659000950          # Твой основной аккаунт
LOBBY_CHANNEL_ID = 1301997599917871205  # Канал создания приватки

bot = commands.Bot(command_prefix="!", self_bot=True, help_command=None)

is_running = True
session_start = None


def format_duration(seconds: int) -> str:
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days > 0:
        parts.append(f"{days} дн.")
    parts.append(f"{hours} ч. {minutes} мин. {secs} сек.")
    return " ".join(parts)


async def notify_owner(text: str):
    """Отправляет сообщение тебе в ЛС."""
    try:
        owner = bot.get_user(OWNER_ID) or await bot.fetch_user(OWNER_ID)
        if owner:
            await owner.send(text)
    except Exception as e:
        print(f"[Ошибка отправки в ЛС] {e}")


def find_target_member(guild: discord.Guild, query: str) -> discord.Member | None:
    """Ищет игрока на сервере по ID, пингу или нику."""
    clean_id = query.strip("<@!>")
    if clean_id.isdigit():
        m = guild.get_member(int(clean_id))
        if m:
            return m

    q = query.lower()
    for m in guild.members:
        if q == m.name.lower() or q == m.display_name.lower():
            return m
    for m in guild.members:
        if q in m.name.lower() or q in m.display_name.lower():
            return m
    return None


def get_active_voice_channel() -> discord.VoiceChannel | None:
    lobby = bot.get_channel(LOBBY_CHANNEL_ID)
    if not lobby:
        return None
    vc = lobby.guild.voice_client
    if vc and vc.is_connected() and isinstance(vc.channel, discord.VoiceChannel):
        return vc.channel
    return None


async def connect_to_lobby():
    global session_start
    lobby = bot.get_channel(LOBBY_CHANNEL_ID)
    if not lobby:
        print(f"[Ошибка] Лобби {LOBBY_CHANNEL_ID} не найдено.")
        return

    vc = lobby.guild.voice_client
    try:
        if vc:
            await vc.disconnect(force=True)
        await lobby.connect(self_deaf=True, self_mute=True)
        if session_start is None:
            session_start = time.time()
        print(f"[ЛОББИ] Зашел в {lobby.name}, жду перекидывания в приватку...")
    except Exception as e:
        print(f"[Ошибка входа в лобби] {e}")


async def hold_voice_loop():
    await bot.wait_until_ready()
    while not bot.is_closed():
        if not is_running:
            await asyncio.sleep(3)
            continue

        lobby = bot.get_channel(LOBBY_CHANNEL_ID)
        if lobby:
            vc = lobby.guild.voice_client
            if not vc or not vc.is_connected():
                await connect_to_lobby()
            else:
                if not vc.self_deaf or not vc.self_mute:
                    await vc.guild.change_voice_state(channel=vc.channel, self_mute=True, self_deaf=True)

        await asyncio.sleep(5)


@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    global session_start

    if member.id != bot.user.id or not is_running:
        return

    # Перекинуло из лобби в созданную приватку
    if before.channel and before.channel.id == LOBBY_CHANNEL_ID and after.channel and after.channel.id != LOBBY_CHANNEL_ID:
        if session_start is None:
            session_start = time.time()

        await asyncio.sleep(1.5)
        try:
            await after.channel.edit(user_limit=1)
            msg = f"✅ Приватка **{after.channel.name}** создана!\nЛимит установлен: **1/1**, наушники отключены. Таймер пошел."
        except Exception as e:
            msg = f"⚠️ Зашел в **{after.channel.name}**, но не смог поставить лимит 1/1: `{e}`"

        print(f"[ПРИВАТКА] {msg}")
        await notify_owner(msg)

    # Вылетел из войса при активном режиме фарма
    elif after.channel is None and is_running:
        print("[ВНИМАНИЕ] Вылетел из войса! Перезахожу через 2 секунды...")
        await asyncio.sleep(2)
        if is_running:
            await connect_to_lobby()


@bot.event
async def on_ready():
    print(f"Селф-бот запущен: {bot.user}")
    print(f"Владелец (управление в ЛС): {OWNER_ID}\n")
    await notify_owner("🟢 **Бот запущен на сервере!** Напиши `/help` для списка команд.")
    bot.loop.create_task(hold_voice_loop())


# --- ПРЯМОЙ ОБРАБОТЧИК КОМАНД В ЛС (РАБОТАЕТ ВСЕГДА) ---
@bot.event
async def on_message(message: discord.Message):
    global is_running, session_start

    # Пропускаем все сообщения, кроме твоих в ЛС
    if message.author.id != OWNER_ID:
        return
    if not isinstance(message.channel, discord.DMChannel):
        return

    text = message.content.strip()
    if not text.startswith("/"):
        return

    parts = text.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    # 1. /help
    if cmd == "/help":
        help_text = (
            "**🎛 Пульт управления приваткой:**\n"
            "`/start` — зайти в лобби, создать приватку (1/1) и начать фарм\n"
            "`/stop` — выйти из войса и поставить фарм на паузу\n"
            "`/showtime` — узнать, сколько времени уже накручено\n"
            "`/limitm <число>` — изменить лимит мест в войсе (например `/limitm 2`)\n"
            "`/kick <ник/ID>` — выгнать участника из приватки\n"
            "`/mute <ник/ID>` — замутить / размутить микрофон участнику в войсе\n"
            "`/gluxo <ник/ID>` — выключить / включить наушники участнику в войсе\n\n"
            "**🔥 Дополнительные команды:**\n"
            "`/lock` — закрыть комнату на замок (лимит 1/1 + запрет входа)\n"
            "`/invite <ник/ID>` — расширить лимит на +1 и выдать человеку доступ\n"
            "`/rename <текст>` — переименовать приватную комнату"
        )
        await message.channel.send(help_text)

    # 2. /start
    elif cmd == "/start":
        if is_running and get_active_voice_channel():
            await message.channel.send("ℹ️ Бот уже сидит в голосовом канале.")
            return
        is_running = True
        session_start = time.time()
        await message.channel.send("▶️ Запускаю фарм! Захожу в канал создания приватки...")
        await connect_to_lobby()

    # 3. /stop
    elif cmd == "/stop":
        is_running = False
        elapsed = int(time.time() - session_start) if session_start else 0
        session_start = None

        lobby = bot.get_channel(LOBBY_CHANNEL_ID)
        if lobby and lobby.guild.voice_client:
            await lobby.guild.voice_client.disconnect(force=True)

        await message.channel.send(f"⏹ Фарм остановлен, вышел из войса.\nИтого за сессию: **{format_duration(elapsed)}**")

    # 4. /showtime
    elif cmd == "/showtime":
        vc_channel = get_active_voice_channel()
        if not vc_channel or not session_start:
            await message.channel.send("🔴 Сейчас аккаунт не находится в голосовом канале.")
            return

        elapsed = int(time.time() - session_start)
        await message.channel.send(
            f"⏱ **Статистика онлайна:**\n"
            f"Канал: **{vc_channel.name}** (`{len(vc_channel.members)}/{vc_channel.user_limit or '∞'}`)\n"
            f"Время в войсе: **{format_duration(elapsed)}**"
        )

    # 5. /limitm
    elif cmd == "/limitm":
        vc_channel = get_active_voice_channel()
        if not vc_channel:
            await message.channel.send("🔴 Бот сейчас не в войсе.")
            return
        if not arg.isdigit() or not (0 <= int(arg) <= 99):
            await message.channel.send("⚠️ Укажи число от `0` до `99` (например `/limitm 2`).")
            return
        try:
            await vc_channel.edit(user_limit=int(arg))
            await message.channel.send(f"✅ Лимит участников в **{vc_channel.name}** изменен на **{arg}**.")
        except Exception as e:
            await message.channel.send(f"❌ Не удалось изменить лимит: `{e}`")

    # 6. /kick
    elif cmd == "/kick":
        vc_channel = get_active_voice_channel()
        if not vc_channel:
            await message.channel.send("🔴 Бот сейчас не в войсе.")
            return
        member = find_target_member(vc_channel.guild, arg)
        if not member or not member.voice or member.voice.channel.id != vc_channel.id:
            await message.channel.send(f"⚠️ Игрок `{arg}` не найден в твоем голосовом канале.")
            return
        try:
            await member.move_to(None)
            await message.channel.send(f"👢 Игрок **{member.display_name}** кикнут из войса.")
        except Exception as e:
            await message.channel.send(f"❌ Не удалось кикнуть: `{e}`")

    # 7. /mute
    elif cmd == "/mute":
        vc_channel = get_active_voice_channel()
        if not vc_channel:
            await message.channel.send("🔴 Бот сейчас не в войсе.")
            return
        member = find_target_member(vc_channel.guild, arg)
        if not member or not member.voice or member.voice.channel.id != vc_channel.id:
            await message.channel.send(f"⚠️ Игрок `{arg}` не найден в твоем голосовом канале.")
            return
        try:
            new_state = not member.voice.mute
            await member.edit(mute=new_state)
            status = "замучен (микрофон выкл)" if new_state else "размучен (микрофон вкл)"
            await message.channel.send(f"🎙 Игрок **{member.display_name}** {status}.")
        except Exception as e:
            await message.channel.send(f"❌ Не удалось изменить мут: `{e}`")

    # 8. /gluxo
    elif cmd == "/gluxo":
        vc_channel = get_active_voice_channel()
        if not vc_channel:
            await message.channel.send("🔴 Бот сейчас не в войсе.")
            return
        member = find_target_member(vc_channel.guild, arg)
        if not member or not member.voice or member.voice.channel.id != vc_channel.id:
            await message.channel.send(f"⚠️ Игрок `{arg}` не найден в твоем голосовом канале.")
            return
        try:
            new_state = not member.voice.mute
            await member.edit(mute=new_state)
            status = "замучен (микрофон выкл)" if new_state else "размучен (микрофон вкл)"
            await message.channel.send(f"🎙 Игрок **{member.display_name}** {status}.")
        except Exception as e:
            await message.channel.send(f"❌ Не удалось изменить мут: `{e}`")

    # 8. /gluxo
    elif cmd == "/gluxo":
        vc_channel = get_active_voice_channel()
        if not vc_channel:
            await message.channel.send("🔴 Бот сейчас не в войсе.")
            return
        member = find_target_member(vc_channel.guild, arg)
        if not member or not member.voice or member.voice.channel.id != vc_channel.id:
            await message.channel.send(f"⚠️ Игрок `{arg}` не найден в твоем голосовом канале.")
            return
        try:
            new_state = not member.voice.deaf
            await member.edit(deafen=new_state)
            status = "оглушен (наушники выкл)" if new_state else "снова слышит (наушники вкл)"
            await message.channel.send(f"🎧 Игрок **{member.display_name}** {status}.")
        except Exception as e:
            await message.channel.send(f"❌ Не удалось изменить состояние наушников: `{e}`")

    # 9. /lock
    elif cmd == "/lock":
        vc_channel = get_active_voice_channel()
        if not vc_channel:
            await message.channel.send("🔴 Бот сейчас не в войсе.")
            return
        try:
            await vc_channel.set_permissions(vc_channel.guild.default_role, connect=False)
            await vc_channel.edit(user_limit=1)
            await message.channel.send(f"🔒 Комната **{vc_channel.name}** закрыта на замок (`1/1` и запрет входа).")
        except Exception as e:
            await message.channel.send(f"❌ Ошибка при закрытии комнаты: `{e}`")

    # 10. /invite
    elif cmd == "/invite":
        vc_channel = get_active_voice_channel()
        if not vc_channel:
            await message.channel.send("🔴 Бот сейчас не в войсе.")
            return
        member = find_target_member(vc_channel.guild, arg)
        if not member:
            await message.channel.send(f"⚠️ Участник `{arg}` не найден на сервере.")
            return
        try:
            current_limit = vc_channel.user_limit or len(vc_channel.members)
            await vc_channel.set_permissions(member, connect=True, speak=True)
            await vc_channel.edit(user_limit=current_limit + 1)
            await message.channel.send(f"🎟 Игроку **{member.display_name}** выдан доступ! Новый лимит: **{current_limit + 1}**.")
        except Exception as e:
            await message.channel.send(f"❌ Не удалось выдать доступ: `{e}`")

    # 11. /rename
    elif cmd == "/rename":
        vc_channel = get_active_voice_channel()
        if not vc_channel:
            await message.channel.send("🔴 Бот сейчас не в войсе.")
            return
        if not arg:
            await message.channel.send("⚠️ Укажи новое название (например `/rename АФК фарм`).")
            return
        try:
            await vc_channel.edit(name=arg[:90])
            await message.channel.send(f"✏️ Комната переименована в **{arg[:90]}**.")
        except Exception as e:
            await message.channel.send(f"❌ Не удалось переименовать комнату: `{e}`")


bot.run(USER_TOKEN)
