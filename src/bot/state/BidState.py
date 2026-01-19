class BidState:
    def __init__(self):
        # 當前競標狀態
        self.tournament_role_id = None
        self.batch_number = None
        self.bid_start_time = None
        self.seed_start = None
        self.seed_end = None
        self.is_bid = False

    def StartBid(self, roleID, startTime , seed_start ,seed_end):
        self.tournament_role_id = roleID
        self.bid_start_time = startTime
        self.seed_start = seed_start
        self.seed_end = seed_end
        self.is_bid = True    

    def Reset(self):
        self.tournament_role_id = None
        self.batch_number = None
        self.bid_start_time = None
        self.seed_start = None
        self.seed_end = None
        self.is_bid = False


# ✅ 全域唯一狀態實體（Singleton）
bid_state = BidState()