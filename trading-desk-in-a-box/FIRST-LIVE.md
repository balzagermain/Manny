# First live run: a very small amount

Phantom / Trust Wallet do **not** connect to Freqtrade. They are only used to *send* funds to
the exchange. The bot trades on the exchange through an API key that can trade but never withdraw.

Freqtrade trades **on its own**, following its strategy. The desk can't stop it, so the
only limits are the money on the account and the bot's config.

## Which exchange
Recommended: **Kraken** (spot). It is MiCA-licensed in the EU, Freqtrade supports it, and it
supports a **stop loss placed on the exchange**, so it holds even if your computer shuts down.
- Bybit spot: Freqtrade supports it, but the stop on the exchange **only works on futures**. On spot
  the stop lives in the bot: if the bot shuts down, the stop is gone.
- Bybit EU (bybit.eu): not supported out of the box by ccxt/Freqtrade. Avoid it for the first run.
- Bybit "global" from the EU: EU residents have been moved to Bybit EU. Don't use it.

## 1. Exchange account that holds only the small amount
- If your main exchange account holds other funds: use a sub-account, or a separate exchange used only by the bot.
- Planned amount: 30–50 USDT. Nothing else on that account.

## 2. Fund it from Phantom
1. Exchange → Deposit → USDT → network **Solana (SOL)** → copy the address.
2. Phantom → USDT → Send → paste the address → **check the first and last 4 characters**.
3. Use the same network on both sides. If the exchange asks for a memo/tag, enter it.
4. Wait until it shows up in the exchange's **Spot** wallet.

## 3. API key (trading only)
Kraken Pro (pro.kraken.com) → Settings → API → Create API key. Permissions:
- Query Funds: **ON**
- Query Open Orders & Trades / Query Closed Orders & Trades: **ON**
- Create & Modify Orders / Cancel & Close Orders: **ON**
- Withdraw Funds: **OFF** · Deposit / Earn / everything else: **OFF**
- IP whitelist: your public IP, if possible
Copy the key and secret straight into the `.env` file (step 5). Never into a chat.

## 4. Install Freqtrade (Docker)
```bash
# install Docker Desktop first
mkdir ft_userdata && cd ft_userdata
# copy bridge/docker-compose.live-small.yml here as docker-compose.yml
docker compose pull
docker compose run --rm freqtrade create-userdir --userdir user_data
```
Copy `bridge/freqtrade-config.live-small.example.json` to `user_data/config.json`, and change
`username`, `password` and `jwt_secret_key`.

## 5. Keys in `.env` (in ft_userdata, next to docker-compose.yml)
```
FREQTRADE__EXCHANGE__KEY=...
FREQTRADE__EXCHANGE__SECRET=...
```

## 6. One day in dry_run with the same config
Set `"dry_run": true`, `docker compose up -d`, open http://127.0.0.1:8080 (FreqUI).
Look at what the strategy would do. `SampleStrategy` is an example, not a strategy with an edge.

## 7. Go live
`"dry_run": false` → `docker compose up -d --force-recreate`.
Check the first trade on FreqUI **and** on the exchange: order filled, stop on the exchange,
balance adds up.

## Emergency stop
`docker compose stop`: the bot stops opening trades. Open positions stay open:
close them on the exchange if needed.
