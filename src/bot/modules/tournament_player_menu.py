import discord
from discord import app_commands
from discord.ext import commands
from .. import db   
from ..state.BidState import bid_state
from ..settings import tournament_config
import time
import asyncio

# 用來存儲任務，以便可以控制是否繼續更新
update_task = None

async def send_embeds(channel, embeds):
    for embed in embeds:
        await channel.send(embed=embed)

def get_latest_data(tournament_role_id):
    embeds = []
    embed_menu = discord.Embed(
        title=f"玩家資訊 (第 1 頁)",
        color=discord.Color.blue()
    )

    players = db.load_tournament_players(tournament_role_id)
    bidders = db.load_tournament_bidder(tournament_role_id)
    seed_start = bid_state.seed_start
    seed_end = bid_state.seed_end
    count = 0
    page = 1
    
    if seed_start is not None and seed_end is not None:
        for player in players:
            if player['seed'] >= seed_start and player['seed'] <= seed_end and player['is_bid'] == 0:
                if count >= 25:  # 超過 25 個，創建新 Embed
                    embeds.append(embed_menu)
                    page += 1
                    embed_menu = discord.Embed(
                        title=f"玩家資訊 (第 {page} 頁)",
                        color=discord.Color.blue()
                    )
                    count = 0  # 重置計數器

                bidder = next((p for p in bidders if p["id"] == player['bidder_id']), None)

                text = (
                    f"玩家名稱: {player['osu_name']}\n"
                    f"最高積分: {player['price']}\n"
                    f"競標者: {bidder['discord_name']}"
                )

                texttt = f"種子序 {player['seed']}"
                embed_menu.add_field(name=texttt, value=text, inline=True)
                count += 1

    embeds.append(embed_menu)  # 添加最後一個 Embed
    return embeds

def setup(bot):
    @bot.tree.command(name="玩家菜單", description="在頻道即時更新玩家資訊，僅主辦可以使用。")
    @app_commands.default_permissions(administrator=True)  # 只有管理員可見
    @app_commands.rename(tournament_role='賽事身分組', is_enable='是否啟用')
    @app_commands.describe(tournament_role='選擇要競標的賽事身分組。', is_enable="開啟或關閉即時訊息。")
    async def player_menu_command(interaction: discord.Interaction, tournament_role: discord.Role, is_enable: bool):
        global update_task  # 讓我們可以管理這個任務
        
        user = interaction.user
        channel = interaction.channel
        tournament_role_id = tournament_role.id
        ch_meun_id = tournament_config.CHANNE_PLAYER_MEUN

        # 限制指令只能在特定頻道使用
        if channel.id != ch_meun_id:
            embed = discord.Embed(
                title="🚫 輸入頻道錯誤",
                description="請在【競標玩家菜單】頻道中使用指令。",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # 檢查是否擁有 "拍賣管理員" 角色
        required_role_name = "拍賣管理員"
        required_role = discord.utils.get(user.roles, name=required_role_name)

        if required_role is None and not user.guild_permissions.administrator:
            embed = discord.Embed(
                title="🚫 權限不足",
                description="您需要具備 `拍賣管理員` 角色或管理員權限才能開始。",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # 如果 is_enable = False，則停止更新
        if not is_enable:
            if update_task and not update_task.done():
                update_task.cancel()
                update_task = None
                await interaction.response.send_message("⏹️ 即時更新已關閉。", ephemeral=True)
            else:
                await interaction.response.send_message("🔹 即時更新已經是關閉狀態。", ephemeral=True)
            return

        # 發送初始訊息
        await interaction.response.send_message("✅ 即時更新已啟用！", ephemeral=True)

        # 啟動背景更新任務
        update_task = asyncio.create_task(update_message_loop(channel, tournament_role_id))

async def update_message_loop(channel, tournament_role_id):
    message = None  # 用來存儲已發送的訊息
    try:
        while True:
            embeds = get_latest_data(tournament_role_id)  # 獲取最新數據
            
            if message is None:  # 第一次運行，發送新訊息
                message = await channel.send("📊 加載中...")
            
            # 編輯已發送的訊息
            await message.edit(content="📊 即時數據更新中...", embeds=embeds)

            await asyncio.sleep(5)  # 每秒更新一次
    except asyncio.CancelledError:
        print("🔴 更新任務已取消")
    except Exception as e:
        print(f"❌ 發生錯誤: {e}")
