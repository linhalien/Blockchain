import hashlib
import random
import time
import math

class Block:
    def __init__(self, epoch, parent_hash, proposer_id):
        self.epoch = epoch
        self.parent_hash = parent_hash
        self.proposer_id = proposer_id
        self.hash = self.generate_hash()

    def generate_hash(self):
        data = f"{self.epoch}{self.parent_hash}{self.proposer_id}"
        return hashlib.sha256(data.encode()).hexdigest()

class Node:
    def __init__(self, node_id, is_byzantine=False):
        self.node_id = node_id
        self.is_byzantine = is_byzantine
        genesis = Block(0, "0", -1)
        # Quản lý danh sách các chuỗi (cho trường hợp fork)
        self.chains = [[genesis]]

    def get_longest_chain(self):
        return max(self.chains, key=len)

    def get_chain_tip(self):
        return self.get_longest_chain()[-1]

    def propose_block(self, epoch):
        if self.is_byzantine:
            print(f"Node {self.node_id} (Byzantine Leader) cố tình không gửi block.")
            return None
            
        tip = self.get_chain_tip()
        block = Block(epoch, tip.hash, self.node_id)
        print(f"Node {self.node_id} đề xuất block cho epoch {epoch}")
        return block

    def vote(self, block):
        if self.is_byzantine:
            return random.choice([True, False])
            
        tip = self.get_chain_tip()
        # Streamlet rule: Ký nếu block nối tiếp đúng tip của chuỗi dài nhất
        return block.parent_hash == tip.hash

    def add_block(self, block):
        # Tối ưu: Nếu block nối tiếp phần tử cuối của một chuỗi, thêm trực tiếp vào chuỗi đó
        for chain in self.chains:
            if chain[-1].hash == block.parent_hash:
                chain.append(block)
                return

        # Nếu là nhánh rẽ (fork) từ giữa chuỗi nào đó, tạo một chuỗi mới từ điểm rẽ nhánh
        for chain in self.chains:
            for idx, b in enumerate(chain):
                if b.hash == block.parent_hash:
                    new_fork = chain[:idx+1] # Copy chuỗi tính từ genesis đến parent block
                    new_fork.append(block)
                    self.chains.append(new_fork)
                    return

    def finalize_check(self):
        chain = self.get_longest_chain()
        if len(chain) < 4:
            return

        b1 = chain[-3]
        b2 = chain[-2]
        b3 = chain[-1]

        # Finalize rule: 3 block notarized ở 3 epoch liên tiếp nối với nhau
        if b2.epoch == b1.epoch + 1 and b3.epoch == b2.epoch + 1:
            if b3.parent_hash == b2.hash and b2.parent_hash == b1.hash:
                print(f"--> Node {self.node_id} FINALIZED block của epoch {b1.epoch}")


class StreamletSimulator:
    def __init__(self, num_nodes, num_byzantine):
        self.nodes = [Node(i, is_byzantine=(i < num_byzantine)) for i in range(num_nodes)]
        self.num_nodes = num_nodes
        self.threshold = math.ceil((2 * num_nodes) / 3)

    def run_epoch(self, epoch, network_split=False):
        print(f"\n===== Epoch {epoch} =====")
        time.sleep(0.05)

        leader_id = epoch % self.num_nodes
        leader = self.nodes[leader_id]
        print(f"Leader là Node {leader_id}")

        block = leader.propose_block(epoch)

        # Mô phỏng timeout do leader Byzantine
        if block is None:
            print("Các node đang chờ block...")
            time.sleep(0.05)
            print("Timeout -> Chuyển sang epoch tiếp theo")
            return

        # Xử lý chia tách mạng thực tế hơn
        active_group = self.nodes
        if network_split:
            print("! Mạng bị chia tách (Network Split) !")
            mid = self.num_nodes // 2
            groupA = self.nodes[:mid]
            groupB = self.nodes[mid:]
            
            # Chỉ nhóm nào chứa leader mới nhận được block để vote
            active_group = groupA if leader in groupA else groupB
            print(f"Do chia tách, chỉ nhóm chứa leader ({len(active_group)} nodes) nhận được block và vote.")

        votes = 0
        for node in active_group:
            time.sleep(0.01)
            if node.vote(block):
                votes += 1

        print(f"Kết quả: {votes}/{self.num_nodes} votes. (Ngưỡng cần đạt: {self.threshold})")

        if votes >= self.threshold:
            print("=> Block đã được NOTARIZED.")
            for node in active_group:
                node.add_block(block)
                node.finalize_check()
        else:
            print("=> Không đủ vote để notarize block này.")

# --------------------------------
# Kịch bản 1: Mọi nút trung thực
# --------------------------------
print("\n=== Kịch bản 1: Mọi nút trung thực ===")
sim1 = StreamletSimulator(num_nodes=5, num_byzantine=0)
for epoch in range(1, 6):
    sim1.run_epoch(epoch)

# --------------------------------
# Kịch bản 2: Một leader Byzantine
# --------------------------------
print("\n=== Kịch bản 2: Leader Byzantine (Node 0) ===")
sim2 = StreamletSimulator(num_nodes=5, num_byzantine=1)
for epoch in range(0, 5):
    sim2.run_epoch(epoch)

# --------------------------------
# Kịch bản 3: Mạng bị chia tách
# --------------------------------
print("\n=== Kịch bản 3: Mạng bị chia tách ===")
sim3 = StreamletSimulator(num_nodes=6, num_byzantine=0)
for epoch in range(1, 3):
    sim3.run_epoch(epoch, network_split=True) # Sẽ thiếu vote do mốc threshold là 4, nhưng nhóm chỉ có 3 node

print("\n--- Mạng đã kết nối lại bình thường ---")
for epoch in range(3, 7):
    sim3.run_epoch(epoch, network_split=False)