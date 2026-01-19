import discord
from discord import app_commands
from discord.ext import commands
from .. import db   
from ..state.BidState import bid_state
from ..settings import tournament_config
import time
import asyncio

# 建立一個鎖，所有使用者共用
lock = asyncio.Lock()  

# 私訊玩家的函數
async def send_dm_by_id(bot, player_id, message):
    try:
        # 使用 fetch_user 通過 ID 獲取用戶
        player = await bot.fetch_user(player_id)
        await player.send(message)  # 發送私訊
    except discord.errors.Forbidden:
        # 如果玩家禁止接收來自伺服器的私訊，會拋出 Forbidden 錯誤
        print(f"無法向 ID {player_id} 的玩家發送私訊，可能是玩家禁用了私訊。")
    except Exception as e:
        print(f"發生錯誤: {e}")

# 歸還上一個隊長的積分
async def repay(self, tournament_role_id, bidders, pickPlayer):
    biddingHistory = db.load_tournament_biddingHistory(tournament_role_id)
    matched = [b for b in biddingHistory if b.get("pickSeed") == pickPlayer['seed']]
    if not matched:
        print("沒有符合的資料")
    else:
        highest = max(matched, key=lambda x: x.get("price", 0))
        last_bidder = next((p for p in bidders if p["id"] == highest["bidder_id"]), None)
        new_points = last_bidder['points'] + highest['price']

        db.update_query(
            table="tournament_bidder",
            data={"points": new_points},
            conditions={"tournament_role_id": tournament_role_id, "id": last_bidder['id']}
        )

        msg = (
            f"您下標的種子序 {pickPlayer['seed']}（{pickPlayer['osu_name']}）已被搶標。\n"
            f"搶標者出價為 {self.bid_points} 積分，因此原先您的下標積分 {highest['price']} 已返還。\n"
            f"目前剩餘 {new_points} 積分可使用。"
        )
        await send_dm_by_id(self.bot, last_bidder['discord_id'], msg)

# 按鈕事件
class ConfirmBidView(discord.ui.View):
    def __init__(self, interaction: discord.Interaction, pick_seed: int, bid_points: int, bot):
        super().__init__()
        self.interaction = interaction
        self.pick_seed = pick_seed
        self.bid_points = bid_points
        self.bot = bot

    @discord.ui.button(label="確認競標", style=discord.ButtonStyle.green)
    async def confirm_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.interaction.user.id:
            await interaction.response.send_message("❌ 你不能確認其他人的競標！", ephemeral=True)
            return

        button.disabled = True  # 按鈕變灰
        await interaction.response.edit_message(content="✅ 競標已確認！", view=self)
        
        # 執行競標邏輯
        await self.process_bid()

    async def process_bid(self):
        # 獲取頻道資訊
        channel = self.interaction.channel

        # 獲取競標者Discord個人資訊
        bidder_discord_id = self.interaction.user.id
        bidder_discord_name = self.interaction.user.nick or self.interaction.user.global_name
        bidder_discord_roles = self.interaction.user.roles
        is_admin = self.interaction.user.guild_permissions.administrator

        # 取得競標資訊
        biddingInformation = bid_state
        float_Time = time.time() - biddingInformation.bid_start_time  # 競標內的相對時間
        bidTime = time.strftime("%H:%M:%S", time.gmtime(float_Time))

        # 限制指令只能在特定頻道使用
        if channel.id != tournament_config.CHANNE_USER_COMMAND:
            embed = discord.Embed(
                title="🚫輸入頻道錯誤",
                description="請在隊長競標頻道中使用指令。",
                color=discord.Color.red()
            )
            await self.interaction.followup.send(embed=embed, ephemeral=True)
            return

        # 檢查是否擁有特定角色名稱或管理員權限
        bidder_role_name = tournament_config.ROLE_BIDDER_NAME
        bidder_role = discord.utils.get(bidder_discord_roles, name=bidder_role_name)
        if not (bidder_role or is_admin):
            embed = discord.Embed(
                title="🚫權限不足",
                description=f"您需要具備 `{bidder_role_name}` 角色權限才能開始拍賣。",
                color=discord.Color.red()
            )
            await self.interaction.followup.send(embed=embed, ephemeral=True)
            return

        # 檢查玩家競標子種區間是否在範圍內
        if self.pick_seed < biddingInformation.seed_start or self.pick_seed > biddingInformation.seed_end:
            embed = discord.Embed(
                title="🚫您選的種子序不在拍賣區間內！",
                description=f"請確認拍賣管理員的競標訊息，競標種子序區間應為 `{biddingInformation.seed_start}`~`{biddingInformation.seed_end}`。",
                color=discord.Color.red()
            )
            await self.interaction.followup.send(embed=embed, ephemeral=True)
            return
        
        # 檢查競標者出價金額是否為設定值的倍數 (看主辦規則是否需要)
        if self.bid_points % tournament_config.BID_INCREMENT != 0:
            embed = discord.Embed(
                title="🚫您的出價積分不正確！",
                description=f"請確認出價金額是否為10的倍數，你的出價：`{self.bid_points}`。",
                color=discord.Color.red()
            )
            await self.interaction.followup.send(embed=embed, ephemeral=True)
            return
        
        # 檢查競標者出價金額是否設定超過上限
        if self.bid_points > tournament_config.BID_MAX_POINTS:
            embed = discord.Embed(
                title="🚫您的出價積分不正確！",
                description=f"出價積分不能超過上限`{self.bid_points}`，你的出價：`{self.bid_points}`。",
                color=discord.Color.red()
            )
            await self.interaction.followup.send(embed=embed, ephemeral=True)
            return
        
        # 檢查競標者出價金額是否設定超過下限
        if self.bid_points < tournament_config.BID_MIN_POINTS:
            embed = discord.Embed(
                title="🚫您的出價積分不正確！",
                description=f"出價積分不能超過下限`{self.bid_points}`，你的出價：`{self.bid_points}`。",
                color=discord.Color.red()
            )
            await self.interaction.followup.send(embed=embed, ephemeral=True)
            return

        async with lock:  # 進入鎖
            # ========================PICK檢查=======================
            players = db.load_tournament_players(biddingInformation.tournament_role_id)
            pick_player = next((p for p in players if p["seed"] == self.pick_seed), None)

            bidders = db.load_tournament_bidder(biddingInformation.tournament_role_id)
            bidder = next((p for p in bidders if p["discord_id"] == bidder_discord_id), None)

            bidder_bid_count = sum(1 for p in players if p.get("bidder_id") == bidder["id"])
            bidder_bid_max_count = tournament_config.PEOPLE_BID_MAX

            # 檢查是否有在比賽名單內
            if pick_player is None:
                embed = discord.Embed(
                    title="🚫未找到該玩家，請聯絡管理員單位！",
                    description="該種子序沒有玩家資料，請確認指令是否正確。",
                    color=discord.Color.red()
                )
                await self.interaction.followup.send(embed=embed, ephemeral=False)
                return
            
            # 檢查是否有被競標過
            if pick_player["is_bid"] == 1:
                embed = discord.Embed(
                    title="🚫該玩家已經被其他隊長競標了！",
                    description=f"該玩家在前幾批次已被 <@&{pick_player['discord_id']}> 競標了！",
                    color=discord.Color.red()
                )
                await self.interaction.followup.send(embed=embed, ephemeral=True)
                return
            
            # 不可重複競標
            if pick_player["bidder_id"] == bidder["id"]:
                embed = discord.Embed(
                    title="🚫不可重複競標！",
                    description=f"該玩家暫時被您已 `{pick_player['price']}` 積分競標。",
                    color=discord.Color.red()
                )
                await self.interaction.followup.send(embed=embed, ephemeral=True)
                return
            
            # 檢查出價金額是否超過最高出價
            if pick_player['price'] > self.bid_points:
                embed = discord.Embed(
                    title="🚫您的出價積分不正確！",
                    description=(
                        f"請確認出價積分有大於最高競標積分。\n"
                        f"您的出價為：`{self.bid_points}`積分\n"
                        f"競標玩家最高積分：`{pick_player['price']}`積分\n"
                    ),
                    color=discord.Color.red()
                )
                await self.interaction.followup.send(embed=embed, ephemeral=True)
                return

            # 是否大於最大隊伍數量
            if bidder_bid_count >= bidder_bid_max_count:
                embed = discord.Embed(
                    title="🚫超過人數限制！",
                    description=f"在你的隊伍中，已經有`{bidder_bid_count}`個有效得標的隊友，無法再進行競標！",
                    color=discord.Color.red()
                )
                await self.interaction.followup.send(embed=embed, ephemeral=True)
                return

            # 檢查競標者
            if bidder is None:
                embed = discord.Embed(
                    title="🚫未找到該競標者，請聯絡管理員單位！",
                    description="該競標者沒有資料，請確認指令是否正確。",
                    color=discord.Color.red()
                )
                await self.interaction.followup.send(embed=embed, ephemeral=False)
                return

            # 檢查競標者下注積分是否沒有超過自身擁有積分
            if bidder['points'] < self.bid_points:
                embed = discord.Embed(
                    title="🚫您的出價金額不正確！",
                    description=(
                        f"請確認出價積分沒有大於你自身所剩積分。\n"
                        f"您的出價為：`{self.bid_points}`積分\n"
                        f"您所剩的積分為：`{bidder['points']}` 積分\n"
                    ),
                    color=discord.Color.red()
                )
                await self.interaction.followup.send(embed=embed, ephemeral=True)
                return
            
            # 檢查玩家隊伍還缺兩個隊友時，最大下標金額只能為: 剩下積分 - (可競標最大隊伍人數(不包含隊長本身) - 隊伍人數 - 1) * 10
            bid_points_max = bidder['points'] - (bidder_bid_max_count - bidder_bid_count - 1) * tournament_config.BID_INCREMENT
            if self.bid_points > bid_points_max:
                embed = discord.Embed(
                    title="🚫您的出價金額不正確！",
                    description=(
                        f"您的出價超過了最大出價。\n"
                        f"您的隊伍目前有：`{bidder_bid_count}`個隊友\n"
                        f"您的最大出價為：`{bid_points_max}`積分\n"
                        f"您的出價為：`{self.bid_points}`積分\n"
                        f"您所剩的積分為：`{bidder['points']}`積分\n"
                    ),
                    color=discord.Color.red()
                )
                await self.interaction.followup.send(embed=embed, ephemeral=True)
                return

            # ========================檢查結束，執行競標成功邏輯程序=======================
            # 歸還上一筆隊長積分
            await repay(self, biddingInformation.tournament_role_id, bidders, pick_player)

            # 扣除競標成功隊長積分
            bidder_new_points = bidder['points'] - self.bid_points
            db.update_query(
                table="tournament_bidder",
                data={"points": bidder_new_points},
                conditions={"tournament_role_id": biddingInformation.tournament_role_id, "id": bidder['id']}
            )

            # 更新玩家所屬隊長
            db.update_query(
                table="tournament_player",
                data={"price": self.bid_points, "bidder_id": bidder["id"]},
                conditions={"tournament_role_id": biddingInformation.tournament_role_id, "seed": self.pick_seed}
            )

            # 寫入歷史紀錄
            biddingHistory_data = {
                "tournament_role_id": biddingInformation.tournament_role_id,
                "batch_number": biddingInformation.batch_number,
                "bidder_id": bidder["id"],
                "pickSeed": self.pick_seed,
                "price": self.bid_points,
                "bidTime": bidTime
            }
            db.insert_query("tournament_biddingHistory", biddingHistory_data)

            # 競標成功訊息
            embed = discord.Embed(
                title="出價成功",
                description=(
                    f"玩家名稱：`{pick_player['osu_name']}`\n"
                    f"種子序：`{self.pick_seed}`\n"
                    f"最高出價為：`{self.bid_points}`\n"
                    f"競標者：<@{bidder_discord_id}>\n"
                    f"該隊的第 `{bidder_bid_count + 1}` 個成員"
                ),
                color=discord.Color.blue()
            )
            await self.interaction.followup.send(embed=embed, ephemeral=False)

            # 所剩積分訊息
            point_msg =f"您所剩的積分為：{bidder_new_points}" 
            await self.interaction.followup.send(point_msg, ephemeral=True)

def setup(bot):
    @bot.tree.command(name="競標", description="在有效期間競標隊友")
    @app_commands.rename(pick_seed='選擇種子序',bid_points='出價積分')
    @app_commands.describe(pick_seed="選擇想競標隊友的種子序", bid_points="最低出價為10積分，最高為980積分")
    @commands.cooldown(1, 5, commands.BucketType.user)  # 每人 5 秒內只能執行一次
    async def bid_command(
        interaction: discord.Interaction,
        pick_seed: int,
        bid_points: int
    ):
        await interaction.response.defer(ephemeral=True, thinking=True)  # 避免超時
        
        # 檢查是否還在時間內競標，超過無法競標
        if not bid_state.is_bid:
            embed = discord.Embed(
                title="⏰  拍賣已經結束！",
                description="上一次的拍賣已經正式結束，請關注拍賣管理員是否有開下一場競標！",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        # 創建確認競標按鈕
        view = ConfirmBidView(interaction, pick_seed, bid_points, bot)
        embed = discord.Embed(
            title="🔨 競標確認",
            description=f"你確定要競標種子序 **{pick_seed}**，價格 **{bid_points}** 積分嗎？",
            color=discord.Color.blue()
        )
        await interaction.followup.send(embed=embed, view=view, ephemeral=True)

    # ✅ **使用 `bot.tree.get_command()` 來執行 `/競標`**
    async def bid_command_alias(interaction: discord.Interaction, pick_seed: int, bid_points: int):
        command = bot.tree.get_command("競標")  # 取得 `/競標` 指令
        if command:
            await command.callback(interaction, pick_seed, bid_points)  # **正確執行**
        else:
            await interaction.response.send_message("找不到競標指令！", ephemeral=True)

    # 🔹 **手動新增 `/bid` 指令**
    bot.tree.add_command(app_commands.Command(
        name="bid",
        description="在有效期間競標隊友",
        callback=bid_command_alias  # **正確指向 alias 函式**
    ))