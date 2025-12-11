import requests
from embit.descriptor import Descriptor
from embit.networks import NETWORKS

# Function to retrieve balance (in satoshis) for a given address using Esplora endpoint
def get_address_data(address):
    url = f"http://localhost:8094/regtest/api/address/{address}"
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            chain_stats = data.get("chain_stats", {})
            funded_txo_count = chain_stats["funded_txo_count"]
            funded_txo_sum = chain_stats["funded_txo_sum"]
            spent_txo_count = chain_stats["spent_txo_count"]
            spent_txo_sum = chain_stats["spent_txo_sum"]
            # Returns balance and tx count
            return {
                "balance": funded_txo_sum - spent_txo_sum,
                "tx_count": funded_txo_count + spent_txo_count
            }
        else:
            # If the API returns a non-200 code, we assume a balance of zero
            return {"balance": 0, "tx_count": 0}
    except Exception as e:
        # On exception (e.g. connection failure), return 0.
        return {"balance": 0, "tx_count": 0}

def main():
    # Our descriptor string
    descriptor_str = "wpkh(tpubD6NzVbkrYhZ4XgiXtGrdW5XDAPFCL9h7we1vwNCpn8tGbBcgfVYjXyhWo4E1xkh56hjod1RhGjxbaTLV3X4FyWuejifB9jusQ46QzG87VKp/*)#adv567t2"
    # Parse the descriptor using embit
    descriptor = Descriptor.from_string(descriptor_str)

    total_balance = 0      
    gap_limit = 10         
    consecutive_unused = 0 
    index = 0              

    # Loop until we reach the gap limit (i.e. 10 consecutive addresses with no balance)
    while consecutive_unused < gap_limit:
        # Derive an address using the current index
        address = descriptor.derive(index).address(network = NETWORKS["regtest"])
        # Retrieve the address's balance (in satoshis)
        data = get_address_data(address)
        
        # If balance is zero, increment the unused counter; otherwise, reset it
        if data["tx_count"] == 0:
            consecutive_unused += 1
        else:
            consecutive_unused = 0
        
        # Add this address's balance to the total
        total_balance += data["balance"]
        index += 1

    # Convert the total from satoshis to Bitcoin (1 BTC = 10^8 satoshis)
    btc_balance = total_balance / 1e8

    # Write the final balance to out.txt. The file will contain a single line with the BTC balance
    with open("out.txt", "w") as f:
        f.write(str(btc_balance))

if __name__ == '__main__':
    main()
