use bitcoin::absolute::LockTime;
use bitcoin::blockdata::locktime::absolute::Height;
use bitcoin::blockdata::opcodes::OP_0;
use bitcoin::blockdata::script::{Builder, ScriptBuf};
use bitcoin::blockdata::transaction::{OutPoint, Sequence, Transaction, TxIn, TxOut};
use bitcoin::consensus::encode;
use bitcoin::hashes::{sha256, Hash};
use bitcoin::secp256k1::{Message, Secp256k1, SecretKey};
use bitcoin::sighash::SighashCache;
use bitcoin::sighash::EcdsaSighashType;
use bitcoin::{Address, Network, PrivateKey, Txid, Witness};
use std::convert::TryInto;
use hex;
use std::fs::File;
use std::io::Write;
use std::str::FromStr;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let secp = Secp256k1::new();

    // Set the private keys
    let privatekey1_hex = "39dc0a9f0b185a2ee56349691f34716e6e0cda06a7f9707742ac113c4e2317bf";
    let privatekey2_hex = "5077ccd9c558b7d04a81920d38aa11b4a9f9de3b23fab45c3ef28039920fdd6d";
    let privatekey1_bytes = hex::decode(privatekey1_hex)?;
    let privatekey2_bytes = hex::decode(privatekey2_hex)?;
    let privatekey1 = PrivateKey {
        compressed: true,
        network: Network::Bitcoin,
        inner: SecretKey::from_slice(&privatekey1_bytes)?,
    };
    let privatekey2 = PrivateKey {
        compressed: true,
        network: Network::Bitcoin,
        inner: SecretKey::from_slice(&privatekey2_bytes)?,
    };

    // Create the witness script (from the hex string)
    // Also the order of public keys in ASM witness script is reverse that of the private keys
    let witness_script_hex = "5221032ff8c5df0bc00fe1ac2319c3b8070d6d1e04cfbf4fedda499ae7b775185ad53b21039bbc8d24f89e5bc44c5b0d1980d6658316a6b2440023117c3c03a4975b04dd5652ae";
    let witness_script = ScriptBuf::from(hex::decode(witness_script_hex)?);

    // Create the P2WSH witness program (SHA256 of the witness script)
    let witness_program = sha256::Hash::hash(witness_script.as_bytes());

    // Create the P2SH redeemScript: OP_0 <witness_program>
    let hash_array: [u8; 32] = <[u8; 32]>::try_from(witness_program.as_ref()).unwrap();
    let redeem_script = Builder::new()
        .push_opcode(OP_0)
        .push_slice(&hash_array)
        .into_script();

    // Create the transaction input
    let previous_txid = Txid::from_slice(&[0u8; 32])?;
    let outpoint = OutPoint {
        txid: previous_txid,
        vout: 0,
    };
    let txin = TxIn {
        previous_output: outpoint,
        script_sig: ScriptBuf::new(),
        sequence: Sequence(0xffffffff),
        witness: Witness::default(),
    };

    // Create the transaction output
    let amount = 100_000;
    let address_str = "325UUecEQuyrTd28Xs2hvAxdAjHM7XzqVF";
    let address = Address::from_str(address_str)?;
    let txout = TxOut {
        value: amount,
        script_pubkey: address.payload.script_pubkey(),
    };
    
    // Create the transaction
    let mut tx = Transaction {
        version: 2,
        lock_time: LockTime::Blocks(Height::min_value()),
        input: vec![txin],
        output: vec![txout],
    };

    // Calculate the segwit signature hash
    let mut cache = SighashCache::new(&tx);
    let sighash = cache.segwit_signature_hash(0, &witness_script, amount, EcdsaSighashType::All)?;
    let message = Message::from_slice(&sighash[..])?;

    // Sign with both private keys and append the sighash type byte
    let sig1 = {
        let sig = secp.sign_ecdsa(&message, &privatekey1.inner);
        let mut sig_ser = sig.serialize_der().to_vec();
        sig_ser.push(EcdsaSighashType::All as u8);
        sig_ser
    };
    let sig2 = {
        let sig = secp.sign_ecdsa(&message, &privatekey2.inner);
        let mut sig_ser = sig.serialize_der().to_vec();
        sig_ser.push(EcdsaSighashType::All as u8);
        sig_ser
    };

    // Create the witness stack: [empty, sig2, sig1, witness_script] as mentioned order provided is reverse
    tx.input[0].witness = Witness::from(vec![
        vec![],
        sig2,
        sig1,
        witness_script.as_bytes().to_vec(),
    ]);

    // Create scriptSig by pushing the redeemScript
    let redeem_bytes = redeem_script.as_bytes();
    let redeem_array: &[u8; 34] = redeem_bytes
        .try_into()
        .expect("Redeem script must be 34 bytes");
    let script_sig = Builder::new().push_slice(redeem_array).into_script();
    tx.input[0].script_sig = script_sig;

    // Serialize and encode the transaction to hex and write it to "out.txt"
    let serialized = encode::serialize(&tx);
    let hex_tx = hex::encode(serialized);
    let mut file = File::create("out.txt")?;
    file.write_all(hex_tx.as_bytes())?;

    Ok(())
}
