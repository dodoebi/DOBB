import discord
from discord.ext import commands
from .settings import discord_config

# 從其他文件導入指令
from bot.modules import (
    tournament_cup_start,
    tournament_host_bid,
    tournament_player_bid,
    tournament_player_menu,
    tournament_team_menu,
)

# 機器人設置
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    print(f"{bot.user} 已上線")
        
    try:
        synced = await bot.tree.sync()
        print(f"已同步 {len(synced)} 個斜線指令")
    except Exception as e:
        print(f"同步斜線指令時出錯: {e}")

# 模組註冊
tournament_cup_start.setup(bot)
tournament_host_bid.setup(bot)
tournament_player_bid.setup(bot)
tournament_player_menu.setup(bot)
tournament_team_menu.setup(bot)

# 啟動 Bot
bot.run(discord_config.DISCORD_TOKEN)