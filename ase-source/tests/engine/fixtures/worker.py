class RelayerWorker:
    def __init__(self, rpc_url: str):
        self.rpc_url = rpc_url
        self.processed_count = 0

    def sync_deposits(self, conn):
        assert self.rpc_url != "", "missing rpc"
        self.processed_count += 1
        return conn.execute("SELECT id FROM deposits")
