import discord
from discord import app_commands
from discord.ext import commands
from .. import db   
from ..state.BidState import bid_state
from ..settings import tournament_config
import time
import asyncio

def setup(bot):
    @bot.tree.command(name="主辦扣錢競標", description="在有效期間競標隊友")
    @app_commands.default_permissions(administrator=True)  # 只有管理員可見
    @app_commands.rename(
        tournament_role='賽事身分組',
        bid_team='競標隊長',
        pick_seed='選擇種子',
        debit_point='扣款積分'
    )
    @app_commands.describe(
        tournament_role='選擇要競標的賽事身分組。',
        bid_team='選擇要競標的隊長。',
        pick_seed='選擇隊友的種子序。',
        debit_point='需要扣多少積分。'
    )
    async def host_bid_command(
        interaction: discord.Interaction,
        tournament_role: discord.Role,
        bid_team: discord.Role,
        pick_seed: int,
        debit_point: int
    ):
        await interaction.response.defer(ephemeral=False, thinking=True)  # 避免超時

        # 獲取頻道資訊
        channel = interaction.channel

        # 獲取執行指令的用戶信息
        user = interaction.user

        # 獲取比賽身分組名稱及ID
        tournament_role_name = tournament_role.name
        tournament_role_id = tournament_role.id

        # 獲取比隊長分組名稱及ID
        bid_team_name = bid_team.name
        bid_team_id = bid_team.id


        # 限制指令只能在特定頻道使用
        if channel.id != tournament_config.CHANNE_USER_COMMAND:
            embed = discord.Embed(
                title="🚫 輸入頻道錯誤",
                description="請在隊長競標頻道中使用指令。",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # 檢查是否擁有特定角色或管理員權限
        has_role = any(role.id == tournament_config.ROLE_HOST for role in user.roles)
        is_admin = user.guild_permissions.administrator
        if not (has_role or is_admin):
            embed = discord.Embed(
                title="🚫  權限不足",
                description="您需要具備 `拍賣管理員` 角色或管理員權限才能開始拍賣。",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # 檢查是否還在時間內，無法執行第二次
        if bid_state.is_bid:
            embed = discord.Embed(
                title="⏰  拍賣還尚未結束！",
                description="需等拍賣結束後才能單獨競標。",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
        
        # ====競標環節====
        # 扣除競標成功隊長積分
        tournament_discord_captain_conditions = {"tournament_role_id": tournament_role_id, "captain_role_id": bid_team_id}
        tournament_discord_captain_data = db.select_query('tournament_discord_captain', conditions=tournament_discord_captain_conditions)
        db.update_query(
            table="tournament_discord_captain",
            data={"captain_points": tournament_discord_captain_data[0]['captain_points'] - debit_point},
            conditions={"tournament_role_id": tournament_role_id, "captain_role_id": tournament_discord_captain_data[0]['captain_role_id']}
        )
        
        # 寫入歷史紀錄
        biddingHistory_data = {
            "tournament_role_id": tournament_role_id,
            "captain_role_id": bid_team_id,
            "player_seed": pick_seed,
            "price": debit_point,
            "bidTime": "00:00:00"
        }
        db.insert_query("tournament_biddingHistory", biddingHistory_data)

        # 更新玩家所屬隊長
        db.update_query(
            table="tournament_player",
            data={"player_price": debit_point, 'is_bid': 1, "captain_role_id": bid_team_id},
            conditions={"tournament_role_id": tournament_role_id, "player_seed": pick_seed}
        )


        tournament_player_conditions = {"tournament_role_id": tournament_role_id, "captain_role_id": bid_team_id}
        tournament_player_data_len = db.select_query('tournament_player', conditions=tournament_player_conditions)
        team_dict_len = len(tournament_player_data_len)

        tournament_player_conditions = {"tournament_role_id": tournament_role_id, "player_seed": pick_seed}
        tournament_player_data = db.select_query('tournament_player', conditions=tournament_player_conditions)
        # 競標成功訊息
        embed = discord.Embed(
            title="<:9_:1335577407905726524>  出價成功",
            description=(
                f"玩家名稱：`{tournament_player_data[0]['player_osu_name']}`\n"
                f"種子序：`{tournament_player_data[0]['player_seed']}`\n"
                f"最高出價為：`{debit_point}`\n"
                f"競標者：<@{tournament_discord_captain_data[0]['captain_discord_id']}>\n"
                f"該隊的 `{team_dict_len + 1}` 個成員"
            ),
            color=discord.Color.blue()
        )

        await interaction.followup.send(embed=embed, ephemeral=False)