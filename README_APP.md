# 股票趋势分析 - 前后端说明

## 结构

- **前端**：`frontend/` — 输入股票代码，展示实时行情、趋势分析、日 K 线图
- **后端**：`backend/` — FastAPI 服务，从新浪获取实时与日 K 数据，做趋势分析后返回 JSON

## 运行方式

1. 在项目根目录 `stock_trend` 下安装后端依赖：

   ```bash
   pip install -r backend/requirements.txt
   ```

2. 启动后端（在项目根目录 `stock_trend` 下执行）：

   ```bash
   python -m uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
   ```

   若提示找不到 uvicorn，先执行：`pip install -r backend/requirements.txt`  
   Windows 下也可直接双击运行根目录的 `run.bat` 启动服务。

3. 浏览器访问：<http://localhost:8000/>  
   输入股票代码（如 `600519`、`000001`）点击「查询」即可。

## API

- `GET /api/stock?code=600519`  
  返回：实时行情、近期日 K 历史、趋势分析结果（含方向、斜率、R²、描述等）。

## 数据来源

- 实时行情与日 K 线均来自新浪接口（见 `stock_data_api.py`）。
