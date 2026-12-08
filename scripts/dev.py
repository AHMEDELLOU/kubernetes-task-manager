"""PyCharm: run this file from the project root after setting DB_* variables."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.migrate import main
import uvicorn

if __name__ == '__main__':
    main()
    uvicorn.run('app.main:app',host='127.0.0.1',port=8088,reload=False)
