from bitcoinrpc.authproxy import AuthServiceProxy, JSONRPCException
import json

# Node access params
RPC_URL = "http://alice:password@127.0.0.1:18443"

def send(rpc, addr, data):
    args = [
        {addr: 100},    # recipient address
        None,           # conf target
        None,
        21,             # fee rate in sats/vb
        None            # Empty option object
    ]
    send_result = rpc.send('send', args)
    assert send_result['complete']
    return send_result['txid']

def list_wallet_dir(rpc):
    result = rpc.listwalletdir()
    return [wallet['name'] for wallet in result['wallets']]

def main():
    rpc = AuthServiceProxy(RPC_URL)

    # Check connection
    info = rpc.getblockchaininfo()
    print(info)

    # Create or load the wallet
    wallet = "testwallet"
    wallets = list_wallet_dir(rpc)

    if wallet not in wallets:
        rpc.createwallet(wallet)
    else:
        try:
            rpc.loadwallet(wallet)
        except JSONRPCException as e:
            if "already loaded" not in str(e):
                raise e

    # Generate a new address
    miningAddress = rpc.getnewaddress()

    # Mine 101 blocks to the new address to activate the wallet with mined coins
    # Note: Block 101: Makes the first set of 50 bitcoins mature and spendable, so we need to mine additional two blocks so that we have 100 bitcoins in the wallet
    rpc.generatetoaddress(103, miningAddress)

    # Destination address and message
    destinationAddress = "bcrt1qq2yshcmzdlznnpxx258xswqlmqcxjs4dssfxt2"
    message = "We are all Satoshi!!"

    # Prepare a transaction to send 100 BTC
    opReturnData = message.encode('utf-8').hex()
    # Prepare the transaction outputs
    outputs = [
        # First output: 100 BTC to the specified address
        {destinationAddress: 100.0},
        # Second output: OP_RETURN output with our message
        {"data": opReturnData}
    ]
    # Set the fee rate to 21 sats/vB
    options = {
        "fee_rate": 21.0
    }

    # Send the transaction
    # Create a raw transaction: Build the basic structure without inputs (empty array [])
    rawTransaction = rpc.createrawtransaction([], outputs)
    # Fund the raw transaction: Bitcoin Core automatically selects appropriate inputs and calculates change
    fundedTransaction = rpc.fundrawtransaction(rawTransaction, options)
    # Sign the funded transaction: Apply digital signatures using the wallet's private keys
    signedTransaction = rpc.signrawtransactionwithwallet(fundedTransaction["hex"])
    # Broadcast the signed transaction: Send the signed transaction to the bitcoin network
    txid = rpc.sendrawtransaction(signedTransaction["hex"])

    # Write the txid to out.txt
    with open("out.txt", "w") as file:
        file.write(f"{txid}")

if __name__ == "__main__":
    main()