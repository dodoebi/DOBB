import discord
from discord import app_commands
from discord.ext import commands
from .. import db   
from ..state.BidState import bid_state
from ..settings import tournament_config
import time
import asyncio

# 隊長所剩積分資訊
def bidders_info(tournament_role_id):
    # 所有隊長剩餘的積分，顯示出來
    bidders = db.load_tournament_bidder(tournament_role_id)

    num = 1
    embed = discord.Embed(
        title=f"該比賽隊長所剩積分資訊",
        color=discord.Color.blue()
    )

    for bidder in bidders:
        text = (
            f"隊長：{bidder['discord_name']}\n"  # 這裡用 <@&...> 來標記角色
            f"所剩積分：{bidder['points']}\n"
        )

        embed.add_field(
            name=f"team_{str(num).zfill(2)}",
            value=text,
            inline=True
        )

        num += 1

    return embed

def setup(bot):
    @bot.tree.command(name="開始拍賣", description="設定拍賣種子序區間範圍、自動倒數計時，該使用指令視為開始競標")
    @app_commands.default_permissions(administrator=True)  # 只有管理員可見
    @app_commands.rename(
        tournament_role='賽事身分組',
        seed_start='起始種子',
        seed_end='結束種子',
        bid_time='競標時間'
    )
    @app_commands.describe(
        tournament_role='選擇要競標的賽事身分組。',
        seed_start='該種子序區間範圍開頭，最小值。',
        seed_end='該種子序區間範圍結束，最大值。',
        bid_time='有效時間倒數，以秒為單位，最大900秒。'
    )
    async def start_bid_command(
        interaction: discord.Interaction,
        tournament_role: discord.Role,
        seed_start: int,
        seed_end: int,
        bid_time: int
    ):
        # 獲取執行指令的用戶信息
        user = interaction.user
        
        # 獲取執行指令的頻道資訊
        channel = interaction.channel
        
        # 獲取錦標賽的身分組名稱及ID
        tournament_role_name = tournament_role.name
        tournament_role_id = tournament_role.id

        # 檢查使用者輸入種子順位是否有誤並修正
        if seed_start > seed_end:
            temp = seed_end
            seed_end = seed_start
            seed_start = temp
        
        # 參數競標時間最大只能900秒
        if bid_time > tournament_config.BIDDING_PERIOD:
            embed = discord.Embed(
                title="🚫參數錯誤！",
                description=f"競標時間設定不能超過{tournament_config.BIDDING_PERIOD}秒！",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # 限制指令只能在特定頻道使用
        if channel.id != tournament_config.CHANNE_USER_COMMAND:
            embed = discord.Embed(
                title="🚫輸入頻道錯誤！",
                description="請在隊長競標頻道中使用指令。",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # 檢查是否擁有特定角色或管理員權限
        host_role_name = tournament_config.ROLE_HOST_NAME
        host_role = discord.utils.get(user.roles, name=host_role_name)
        is_admin = user.guild_permissions.administrator
        if not (host_role or is_admin):
            embed = discord.Embed(
                title="🚫權限不足！",
                description=f"您需要具備 `{host_role_name}` 角色或管理員權限才能開始拍賣。",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # 檢查是否還在時間內，無法執行第二次
        if bid_state.is_bid:
            embed = discord.Embed(
                title="⏰拍賣還尚未結束！",
                description="您上一次的拍賣還沒正式結束，請結束後再執行一次指令",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # =====競標開始流程======
        # 抓取比賽競標批次，抓取SQL tournament_biddingHistory
        tournament_biddingHistory_conditions = {"tournament_role_id": tournament_role_id}
        tournament_biddingHistory_sort = {"batch_number": "desc"}
        tournament_biddingHistory_data = db.select_query('tournament_biddingHistory', conditions=tournament_biddingHistory_conditions, sort=tournament_biddingHistory_sort)
        if len(tournament_biddingHistory_data) == 0 or tournament_biddingHistory_data is None:
            bid_state.batch_number = 1
        else:
            bid_state.batch_number = tournament_biddingHistory_data[0]['batch_number'] + 1

        # 競標開始，可以讓使用者進行下注    
        bid_state.StartBid(tournament_role_id, time.time(), seed_start, seed_end)

        # 通知用戶拍賣開始
        embed_start = discord.Embed(
            title=f"競標開始！",
            description=(
                f"競標賽事名稱：`{tournament_role_name}`\n"
                f"批次：第`{bid_state.batch_number}`批\n"
                f"種子區間：`{seed_start}-{seed_end}`\n"
                f"競標時間為：`{bid_time}` 秒 \n"
            ),
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed_start, ephemeral=False)

        # 倒數計時（分段進行）
        for remaining in range(bid_time, 0, -1):
            if remaining % 60 == 0:  # 每分鐘提醒一次
                await interaction.followup.send(f"剩餘時間：{remaining // 60} 分鐘", ephemeral=False)
            await asyncio.sleep(1)

        # 拍賣結束通知
        embed_end = discord.Embed(
            title="⏰ 競標結束！",
            description="競標已結束，稍後 5 秒公布已被競標玩家，感謝您的參與！",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=embed_end, ephemeral=False)

        # 競標結束
        bid_state.Reset()

        # 倒數計時
        await asyncio.sleep(5)

        # 在這裡可以添加拍賣結束後的處理邏輯，例如確定最高出價者等
        # 在另一個頻道單獨顯示player所有的競標資訊及過程
        # 查詢競標現況，把做標記的player顯示出來
        players = db.load_tournament_players(tournament_role_id)
        
        seed_players = [
            p for p in players
            if p.get("seed") is not None
            and seed_start <= int(p["seed"]) <= seed_end
        ]

        if seed_players:
            not_bid_players = [
                p for p in seed_players
                if p.get("bidder_id") is None
            ]

            bid_players = [
                p for p in seed_players
                if p.get("bidder_id") is not None
            ]

            if not_bid_players:
                embed_not_bid_play = discord.Embed(
                    title=f"此批未被競標玩家",
                    color=discord.Color.blue()
                )

                for player in not_bid_players:
                    text = f"種子序: {player['seed']}"
                    embed_not_bid_play.add_field(name=player['osu_name'], value=text, inline=True)

                await interaction.followup.send(embed=embed_not_bid_play, ephemeral=False)

            if bid_players:
                bidders = db.load_tournament_bidder(tournament_role_id)
                

                embed_bid_play = discord.Embed(
                    title=f"此批被競標玩家資訊",
                    color=discord.Color.blue()
                )

                for player in bid_players:
                    bidder = next((p for p in bidders if p["id"] == player["bidder_id"]), None)
                    
                    text = (
                        f"種子序: {player['seed']} \n"
                        f"競標積分: {player['price']} \n"
                        f"競標者: {bidder['discord_name']}"
                    )
                    embed_bid_play.add_field(name=player['osu_name'], value=text, inline=True)

                await interaction.followup.send(embed=embed_bid_play, ephemeral=False)
        else:
            embed_bid_play = discord.Embed(
                title=f"🚫無競標玩家資料",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed_bid_play, ephemeral=False)

        # 執行更新，把已被競標之玩家做上標記
        db.update_query(
            table="tournament_player",
            data={"is_bid": 1},
            conditions={"tournament_role_id": tournament_role_id, "bidder_id": "IS NOT NULL"}
        )

        # 隊長所剩積分資訊
        embed_bidders_info = bidders_info(tournament_role_id)
        await interaction.followup.send(embed=embed_bidders_info, ephemeral=False)