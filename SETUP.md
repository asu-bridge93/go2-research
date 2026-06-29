Go2 WebUI構築時にインストール・設定したもの一覧
1. Python
項目	内容
用途	WebUI・SDK実行環境
推奨	Python 3.9〜3.11
試したバージョン	3.11、3.9
問題点	SDKとの相性により3.11で動作しないライブラリが存在する場合があった
インストール
Mac

brew install python@3.11

確認

python3 --version


2. venv
Python仮想環境

python3 -m venv venv

有効化
Mac

source venv/bin/activate

Windows

venv\Scripts\activate

終了

deactivate



3. pip
ライブラリ管理
更新

python -m pip install --upgrade pip


4. Unitree SDK
GitHubから取得

git clone ...

利用したディレクトリ

unitree_sdk2_python

構成

example/
unitree_sdk2py/
build/


5. CycloneDDS
Go2とのDDS通信で必須
インストール

brew install cyclonedds

または

sudo apt install cyclonedds



create domain error


ChannelFactory create domain error


6. CMake


brew install cmake

Ubuntu

sudo apt install cmake

このあとDDS関係が正常になった記憶があります。

7. FastAPI
Webサーバ

pip install fastapi

用途

GET /
GET /status
POST /cmd


8. Uvicorn
ASGIサーバ

pip install uvicorn

起動

python -m uvicorn app:app --reload

または

uvicorn app:app --reload



9. OpenCV
映像取得

pip install opencv-python

用途

MJPEG生成


10. NumPy

pip install numpy

SDK依存

11. Requests
API通信用

pip install requests


12. Pydantic
FastAPI依存

pip install pydantic


13. Jinja2
テンプレート

pip install jinja2


14. python-multipart
フォーム送信

pip install python-multipart


15. Git
SDK取得

git clone


16. Homebrew（Mac）
各種ライブラリ管理

brew install

利用
* Python
* CMake
* CycloneDDS

17. requirements.txt
最後に整理したライブラリ

fastapi
uvicorn
opencv-python
numpy
requests
pydantic
python-multipart
jinja2


