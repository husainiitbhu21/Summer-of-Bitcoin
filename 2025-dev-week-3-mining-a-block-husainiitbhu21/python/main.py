import json
import hashlib
import struct
import time
import binascii
from pathlib import Path

# Constants
DIFFICULTY_TARGET = bytes.fromhex("0000ffff00000000000000000000000000000000000000000000000000000000")
MEMPOOL_DIR = "mempool"
OUTPUT_FILE = "out.txt"
MAX_BLOCK_WEIGHT = 3900000
WITNESS_RESERVED_VALUE = bytes.fromhex('0000000000000000000000000000000000000000000000000000000000000000')

def convert_amount_hex(amount):
    # Create 8-byte buffer initialized with zeros
    buffer = bytearray(8)
    
    # Convert to hex and handle odd length
    hex_str = format(amount, 'x')
    if len(hex_str) % 2 != 0:
        hex_str = '0' + hex_str
    
    # Convert to bytes, reverse, and get hex
    original_bytes = bytes.fromhex(hex_str)
    reversed_bytes = original_bytes[::-1]
    
    # Write to buffer (automatically truncates if > 8 bytes)
    buffer[:len(reversed_bytes)] = reversed_bytes[:8]
    
    return bytes(buffer).hex()

def generate_merkle_root(txids):
    if len(txids) == 0:
        return None

    # Reverse all the txids
    level = [(bytes.fromhex(txid))[::-1].hex() for txid in txids]

    while len(level) > 1:
        next_level = []

        for i in range(0, len(level), 2):
            if i + 1 == len(level):
                # If No. of Elements == odd, duplicate the last one
                pair_hash = hash256(level[i] + level[i])
            else:
                pair_hash = hash256(level[i] + level[i + 1])
            next_level.append(pair_hash)

        level = next_level

    return level[0]


def calculate_witness_commitment(wtxids):
    witness_root = generate_merkle_root(wtxids)
    combined = witness_root + WITNESS_RESERVED_VALUE.hex()
    return hash256(combined)

def hash256(input_hex):
    first_hash = hashlib.sha256(bytes.fromhex(input_hex)).digest()
    return hashlib.sha256(first_hash).digest().hex()

def verify_hash(header, difficulty):
    # First SHA256 hash
    h1 = hashlib.sha256(bytes.fromhex(header)).digest()
    
    # Second SHA256 hash
    h2 = hashlib.sha256(h1).digest()
    
    # Reverse the bytes (python bytes are immutable, so we need to convert)
    reversed_hash = bytearray(h2)
    reversed_hash.reverse()
    
    # Convert back to bytes for comparison
    final_hash = bytes(reversed_hash)
    
    # Return the comparison result
    return int.from_bytes(final_hash, 'big') <= int.from_bytes(DIFFICULTY_TARGET, 'big')

def load_transactions():
    """Load all transactions from the mempool directory"""
    transactions = []
    mempool_path = Path(MEMPOOL_DIR)
    
    if mempool_path.exists() and mempool_path.is_dir():
        for file_path in mempool_path.glob("*.json"):
            if file_path.name == 'mempool.json':
                continue
            try:
                with open(file_path, 'r') as file:
                    tx_data = json.load(file)
                    tx = {k: tx_data[k] for k in ["txid", "fee", "weight"] if k in tx_data}
                    transactions.append(tx)
            except json.JSONDecodeError:
                print(f"Error decoding JSON in {file_path}")
    else:
        print(f"Mempool directory {MEMPOOL_DIR} not found or not a directory")
    
    return transactions

def create_serialized_coinbase_transaction(amount, transactionIDs):
    """Create a simple coinbase transaction"""
    version = "01000000"
    marker = "00"
    flag = "01"
    input_count = "01"
    txid = "0000000000000000000000000000000000000000000000000000000000000000"
    vout = "ffffffff"
    script_sig_size = "25"
    script_sig = "03233708184d696e656420627920416e74506f6f6c373946205b8160a4256c0000946e0100"
    sequence = "ffffffff"
    output_count = "02"
    value = convert_amount_hex(amount)
    script_pub_key_size = "19"
    script_pub_key = "76a914edf10a7fac6b32e24daa5305c723f3de58db1bc888ac"
    witnessamount = "0000000000000000"

    wtxids = ["0000000000000000000000000000000000000000000000000000000000000000"]
    for i in range(1, len(transactionIDs)):
        transactionID = transactionIDs[i]
        with open(f'./mempool/{transactionID}.json', 'r') as f:
            tx = json.load(f)
        parsedHex = tx["hex"]
        wtxid = hash256(parsedHex)
        wtxid = (bytes.fromhex(wtxid))[::-1].hex()
        wtxids.append(wtxid)
    witness_commitment = calculate_witness_commitment(wtxids)
    witnessScriptpubkey = f"6a24aa21a9ed{witness_commitment}"
    witnessScriptpubkey_size = "26"
    stackitems = "01"
    stackitemssize = "20"
    witness_item = "0000000000000000000000000000000000000000000000000000000000000000"
    locktime = "00000000"

    result = (
                version + 
                marker + 
                flag + 
                input_count + 
                txid + 
                vout + 
                script_sig_size + 
                script_sig + 
                sequence + 
                output_count + 
                value + 
                script_pub_key_size + 
                script_pub_key + 
                witnessamount + 
                witnessScriptpubkey_size + 
                witnessScriptpubkey + 
                stackitems + 
                stackitemssize + 
                witness_item + 
                locktime
    )

    return result

def mine_block(merkle_root):
    """Mine a block with the merkle root"""
    version = (4).to_bytes(4, 'little').hex()
    previous_block = '0' * 64
    current_time = int(time.time())
    time_le = current_time.to_bytes(4, 'little').hex()
    bits = 'ffff001f'
    nonce = 1

    while True:
        # Convert nonce to 4-byte little-endian hex
        nonce_le = nonce.to_bytes(4, 'little').hex()
        
        # Construct block header
        block_header = (
            version +
            previous_block +
            merkle_root +
            time_le +
            bits +
            nonce_le
        )
        
        # Check if hash meets target difficulty
        if verify_hash(block_header, DIFFICULTY_TARGET):
            return block_header  
        
        nonce += 1

def main():
    transactions = load_transactions()

    # Sort transactions based on fee
    sorted_transactions = sorted(transactions, key=lambda tx: tx['fee'], reverse=True)

    # Get amount and transactionIDs
    totalweight = 0
    amount = 0
    transactionIDs = ["0000000000000000000000000000000000000000000000000000000000000000"]
    for tx in sorted_transactions:
        if totalweight > MAX_BLOCK_WEIGHT:
            break
        amount += tx["fee"]
        totalweight += tx["weight"]
        transactionIDs.append(tx["txid"])
    
    # Calculate the required data
    merkleRoot = generate_merkle_root(transactionIDs)
    blockHeader = mine_block(merkleRoot)
    coinbase_transaction = create_serialized_coinbase_transaction(amount, transactionIDs)

    with open(OUTPUT_FILE, 'w', newline = '') as f:
        f.write(f"{blockHeader}\n")
        f.write(f"{coinbase_transaction}\n")
        for txid in transactionIDs:
            f.write(f"{txid}\n")

if __name__ == "__main__":
    main()