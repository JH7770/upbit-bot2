# Upbit Bot

Algorithmic trading framework for Upbit spot markets supporting scalping and momentum strategies with paper trading by default.

## Features
- CCXT-based exchange abstraction with paper broker fallback
- Configurable scalping and momentum strategies
- Risk management enforcing position sizing, stop loss, take profit, and trailing stops
- Backtesting engine with fee and slippage modeling
- Real-time runner with retry logic and safety checks for live mode
- Performance metrics including win rate, drawdown, expectancy, and Sharpe ratio

## Installation
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configuration
1. Copy the example secrets and provide your Upbit API keys (required only for live trading):
   ```bash
   cp config/secrets.example.env .env
   ```
   Edit `.env` and set:
   ```env
   UPBIT_API_KEY=your_api_key
   UPBIT_SECRET=your_secret
   ```
2. Adjust trading parameters in `config/settings.yaml` for markets, risk, and strategy tuning.

## Usage
### Backtest
```bash
python -m src.backtest --strategy scalping --config config/settings.yaml --data data/sample.csv
```

### Paper Trading
```bash
python -m src.runner --mode paper --strategy momentum --config config/settings.yaml
```

### Live Trading (disabled unless `mode=live` is set explicitly)
```bash
python -m src.runner --mode live --strategy scalping --config config/settings.yaml
```
The runner prompts for confirmation before enabling live trades and performs a dry run check. Without `--mode live`, all orders are routed to the paper broker.

## Requirements
See `requirements.txt` for Python dependencies.

## Notes
- All timestamps are logged in Asia/Seoul timezone.
- Default fees assume 0.05% per side (0.1% round-trip) and a baseline slippage of 0.02%.
- Perform at least two weeks of paper trading before enabling live mode.
