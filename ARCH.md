# Unitree Go2 Web Controller — ソースコード完全解説

> **対象読者**: ロボット工学・Web プログラミング初心者の学部生
> **プロジェクト名**: `go2_webui`

---

## 1. プロジェクトの目的 — 何をするシステムか？

このプロジェクトは、**Unitree Go2（四足歩行ロボット）を Web ブラウザから遠隔操作するシステム** です。

具体的には、以下のことが行えます：

| 機能 | 説明 |
|------|------|
| 🎥 カメラ映像の表示 | ロボット搭載カメラのリアルタイム映像をブラウザに表示 |
| 🎮 移動操作 | 前進・後退・左旋回・右旋回・停止 |
| 🦿 姿勢操作 | 立つ (Stand) / 座る (Sit) |
| 📊 テレメトリ表示 | バッテリー残量、IMU（姿勢角）、動作モード |
| 📶 ネットワーク監視 | RTT（遅延）、ジッター、パケットロス率 |

> [!NOTE]
> **研究的な位置づけ**: 本システムは「人間がロボットを直感的に操作できるWebインターフェース」を提供する **テレオペレーション (遠隔操縦) システム** です。遠隔地からロボットを操作するために必要な映像・操作・状態監視の3要素がすべて揃っています。

---

## 2. システム全体像 — アーキテクチャ図

```mermaid
graph TB
    subgraph "ユーザー側（PC / スマホ）"
        Browser["Web ブラウザ"]
    end

    subgraph "サーバー（PC）"
        FastAPI["FastAPI サーバー<br/>app.py"]
        Camera["Go2Camera<br/>go2_camera.py"]
        Controller["Go2Controller<br/>go2_controller.py"]
        Telemetry["Go2Telemetry<br/>go2_telemetry.py"]
        NetMon["NetworkMonitor<br/>network_monitor.py"]
        Config["config.py"]
    end

    subgraph "ロボット（Go2）"
        Go2["Unitree Go2<br/>192.168.123.161"]
    end

    Browser -->|"HTTP GET /"| FastAPI
    Browser -->|"HTTP GET /video_feed"| FastAPI
    Browser -->|"HTTP POST /cmd/{cmd}"| FastAPI
    Browser -->|"HTTP GET /status"| FastAPI

    FastAPI --> Camera
    FastAPI --> Controller
    FastAPI --> Telemetry
    FastAPI --> NetMon

    Camera <-->|"DDS (VideoClient)"| Go2
    Controller <-->|"DDS (SportClient)"| Go2
    Telemetry <-->|"DDS (Subscribe)"| Go2
    NetMon -->|"ICMP Ping"| Go2

    Config -.->|"設定値を提供"| FastAPI
    Config -.-> Controller
```

### 技術スタック概要

| レイヤー | 技術 | 役割 |
|----------|------|------|
| フロントエンド | HTML + CSS + JavaScript | ブラウザUI |
| バックエンド | **FastAPI** (Python) | WebAPI サーバー |
| ロボット通信 | **DDS (CycloneDDS)** + unitree_sdk2py | ロボットとのデータ送受信 |
| 映像 | **MJPEG** ストリーミング | カメラ映像の配信 |
| ネットワーク監視 | **ICMP Ping** | 通信品質の計測 |

---

## 3. 通信プロトコル — DDS とは何か？

> [!IMPORTANT]
> DDS を理解することが、このプロジェクトの核心を理解する鍵です。

### DDS (Data Distribution Service) の基本

DDS は **リアルタイム分散通信** のためのミドルウェア規格です。ロボットの世界では ROS 2 の通信基盤としても使われています。

```
┌──────────────┐     DDS トピック      ┌──────────────┐
│  Publisher   │ ──── "rt/sportmodestate" ────▶ │  Subscriber  │
│ （ロボット側） │                              │ （PC 側）     │
└──────────────┘                              └──────────────┘
```

- **Publisher（発行者）**: データを送信する側。Go2ロボットが自分の状態を発信します。
- **Subscriber（購読者）**: データを受信する側。このプロジェクトのPCが状態を受信します。
- **Topic（トピック）**: データの種類を表す名前。`"rt/sportmodestate"` や `"rt/lowstate"` など。

### このプロジェクトでの DDS の使われ方

| 通信方向 | トピック / API | 説明 |
|----------|---------------|------|
| PC → Go2 | `SportClient.Move()` | 移動コマンドの送信 |
| PC → Go2 | `SportClient.StandUp()` | 姿勢コマンドの送信 |
| Go2 → PC | `"rt/sportmodestate"` | 動作モード・IMU情報の受信 |
| Go2 → PC | `"rt/lowstate"` | バッテリー・IMU情報の受信 |
| PC ↔ Go2 | `VideoClient.GetImageSample()` | カメラ画像の取得 |

### CycloneDDS 設定ファイル — [cyclonedds.xml](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/cyclonedds.xml)

```xml
<CycloneDDS>
  <Domain Id="any">
    <General>
      <Interfaces>
        <NetworkInterface name="en12"/>   <!-- 使用するNIC -->
      </Interfaces>
      <AllowMulticast>false</AllowMulticast>  <!-- マルチキャスト無効 -->
    </General>
    <Discovery>
      <Peers>
        <Peer Address="192.168.123.161"/>  <!-- Go2 の IP アドレス -->
      </Peers>
    </Discovery>
  </Domain>
</CycloneDDS>
```

- `en12`: PC側のネットワークインターフェース名（USBイーサネットアダプタなど）
- `192.168.123.161`: Go2 ロボットの固定 IP アドレス
- マルチキャスト無効 → **ユニキャスト (1対1)** で直接通信

---

## 4. 各モジュールの詳細解説

### 4.1 設定ファイル — [config.py](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/config.py)

```python
GO2_INTERFACE = "en12"        # DDS 通信に使うネットワークIF名
CAMERA_SOURCE = 0             # カメラソース（0=Macカメラ/URL=ロボットカメラ）
LINEAR_SPEED = 0.3            # 前進・後退の速度 [m/s]
ANGULAR_SPEED = 0.5           # 旋回速度 [rad/s]
```

> **ポイント**: 速度やネットワーク設定を一箇所に集約することで、実験条件を変更する際にこのファイルだけ編集すれば済むようになっています。これはソフトウェア工学で「設定の外部化」と呼ばれるベストプラクティスです。

---

### 4.2 メインアプリケーション — [app.py](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/app.py)

このファイルがシステム全体を統合する **エントリーポイント** です。

#### 初期化部分 (L1–L25)

```python
ChannelFactoryInitialize(0, GO2_INTERFACE)  # DDS通信チャネルの初期化

robot = Go2Controller()                      # ロボット操作モジュール
camera = Go2Camera()                         # カメラ映像モジュール
telemetry = Go2Telemetry()                   # テレメトリ受信モジュール
network_monitor = NetworkMonitor(target_ip="192.168.123.161")  # ネットワーク監視
```

`ChannelFactoryInitialize` が最初に呼ばれ、DDS の通信基盤が初期化されます。その後、各モジュールがインスタンス化されます。

#### API エンドポイント一覧

| メソッド | パス | 機能 | 該当行 |
|----------|------|------|--------|
| GET | `/` | Web UI の HTML を返す | [L28–L33](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/app.py#L28-L33) |
| GET | `/video_feed` | MJPEG ストリーミング | [L36–L41](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/app.py#L36-L41) |
| POST | `/cmd/{cmd}` | ロボット操作コマンド | [L44–L67](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/app.py#L44-L67) |
| GET | `/status` | テレメトリ＋ネットワーク状態 | [L70–L88](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/app.py#L70-L88) |

#### コマンドルーティング (L44–L67)

```python
@app.post("/cmd/{cmd}")
def command(cmd: str):
    if cmd == "forward":
        robot.forward()
    elif cmd == "backward":
        robot.backward()
    # ... 省略 ...
    return {"ok": True, "cmd": cmd}
```

ブラウザから `POST /cmd/forward` のようなリクエストが送られると、`Go2Controller` の対応するメソッドが呼ばれます。

---

### 4.3 ロボット操作 — [go2_controller.py](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/go2_controller.py)

```python
class Go2Controller:
    def __init__(self):
        self.client = SportClient()   # Unitree SDK の高レベルAPI
        self.client.SetTimeout(3.0)   # タイムアウト 3秒
        self.client.Init()            # DDS チャネルに接続
```

#### 動作コマンドの仕組み

`SportClient.Move(vx, vy, vyaw)` は 3つの引数を取ります：

| 引数 | 意味 | 単位 |
|------|------|------|
| `vx` | 前後方向の速度 | m/s |
| `vy` | 横方向の速度 | m/s（このコードでは未使用=0） |
| `vyaw` | 旋回の角速度 | rad/s |

```python
def forward(self):
    self.client.Move(LINEAR_SPEED, 0.0, 0.0)   # 前進: vx=0.3, vy=0, vyaw=0

def left(self):
    self.client.Move(0.0, 0.0, ANGULAR_SPEED)  # 左旋回: vx=0, vy=0, vyaw=0.5
```

> [!TIP]
> `Move()` は **1回呼ぶとその瞬間の速度を指令する** ため、ボタンを押した時だけロボットが動きます。Stop コマンドで `StopMove()` を呼ぶと停止します。

---

### 4.4 カメラ映像 — [go2_camera.py](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/go2_camera.py)

#### MJPEG ストリーミングの仕組み

```mermaid
sequenceDiagram
    participant Browser as ブラウザ
    participant FastAPI as FastAPIサーバー
    participant Camera as Go2Camera
    participant Robot as Go2ロボット

    Browser->>FastAPI: GET /video_feed
    FastAPI->>Camera: mjpeg_generator()
    loop 無限ループ（約30fps）
        Camera->>Robot: GetImageSample()
        Robot-->>Camera: 画像バイト列
        Camera->>Camera: デコード → リサイズ → JPEG圧縮
        Camera-->>FastAPI: JPEG フレーム
        FastAPI-->>Browser: multipart/x-mixed-replace
    end
```

#### コードの流れ

```python
def mjpeg_generator(self):
    while True:
        code, data = self.client.GetImageSample()      # ① DDSで画像取得
        image_data = np.frombuffer(bytes(data), dtype=np.uint8)
        frame = cv2.imdecode(image_data, cv2.IMREAD_COLOR)  # ② デコード
        frame = cv2.resize(frame, (640, 360))            # ③ リサイズ
        ret, jpeg = cv2.imencode(".jpg", frame)          # ④ JPEG圧縮
        yield (                                          # ⑤ MJPEG形式で送出
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n"
            + jpeg.tobytes()
            + b"\r\n"
        )
        time.sleep(0.03)                                 # ⑥ ~30fps制御
```

> [!NOTE]
> **MJPEG** は「Motion JPEG」の略で、JPEG画像を連続送信することで動画のように見せる方式です。WebSocket や WebRTC と比べてシンプルで実装が容易ですが、圧縮効率は低いです。

---

### 4.5 テレメトリ受信 — [go2_telemetry.py](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/go2_telemetry.py)

ロボットの内部状態を **DDS のサブスクリプション（購読）** で受信するモジュールです。

#### 2つの DDS トピックを購読

```python
# 高レベル状態（動作モード、IMU）
self.sport_sub = ChannelSubscriber("rt/sportmodestate", SportModeState_)
self.sport_sub.Init(self._sport_callback, 10)

# 低レベル状態（バッテリー、IMU）
self.low_sub = ChannelSubscriber("rt/lowstate", LowState_)
self.low_sub.Init(self._low_callback, 10)
```

| トピック | データ型 | 取得できる情報 |
|----------|----------|---------------|
| `rt/sportmodestate` | `SportModeState_` | 動作モード、IMU（姿勢角） |
| `rt/lowstate` | `LowState_` | バッテリー残量(SOC)、IMU（姿勢角） |

#### コールバック関数

DDS からデータが届くと自動的に呼ばれます（**イベント駆動**）：

```python
def _sport_callback(self, msg: SportModeState_):
    with self.lock:                          # スレッドセーフにするためロック
        self.last_sport_update = time.time() # 最終更新時刻を記録
        self.mode = str(msg.mode)            # 動作モード
        self._set_imu_from_msg(msg)          # IMU角度を取得

def _low_callback(self, msg: LowState_):
    with self.lock:
        self.last_low_update = time.time()
        self.battery = msg.bms_state.soc     # バッテリー残量 (%)
        self._set_imu_from_msg(msg)
```

#### IMU データの取得

```python
def _set_imu_from_msg(self, msg):
    rpy = msg.imu_state.rpy
    self.roll  = math.degrees(rpy[0])   # ラジアン → 度に変換
    self.pitch = math.degrees(rpy[1])
    self.yaw   = math.degrees(rpy[2])
```

| 角度 | 意味 | イメージ |
|------|------|----------|
| **Roll** | 左右の傾き | ロボットが横に倒れる方向 |
| **Pitch** | 前後の傾き | ロボットが前のめり / 仰け反る方向 |
| **Yaw** | 水平回転 | ロボットの向いている方角 |

#### 接続判定

```python
sport_connected = (now - self.last_sport_update) < 3.0  # 3秒以内に更新があれば接続中
```

最後にデータを受信してから **3秒以上** 経過すると「切断」と判定されます。

---

### 4.6 ネットワーク監視 — [network_monitor.py](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/network_monitor.py)

ICMP Ping でロボットとの通信品質を計測します。

#### 計測する指標

| 指標 | 計算方法 | 意味 |
|------|----------|------|
| **RTT** | 1回の ping の往復時間 | 通信の遅延 (ms) |
| **Jitter** | 直近20回の RTT の最大値-最小値 | 遅延のばらつき |
| **Loss** | `fail / (success + fail) × 100` | パケットロス率 (%) |
| **Quality** | RTT と Loss から総合判定 | Good / Warning / Poor / Lost |

#### 品質判定ロジック

```python
if rtt is None:
    status = "Lost"          # ping に応答なし
elif rtt < 30 and loss < 5:
    status = "Good"          # RTT < 30ms かつ Loss < 5%
elif rtt < 100:
    status = "Warning"       # RTT < 100ms
else:
    status = "Poor"          # RTT ≥ 100ms
```

> [!NOTE]
> `deque(maxlen=20)` を使って **直近20回分** の RTT 履歴だけを保持しています。古いデータは自動的に破棄されるため、メモリ効率が良いです。

---

### 4.7 フロントエンド — [index.html](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/templates/index.html) + [style.css](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/static/style.css)

#### 画面レイアウト

```
┌──────────────────────────────────────────────┐
│  Unitree Go2 Web Controller (ヘッダー)       │
├──────────────────────────────────┬───────────┤
│                                 │ Telemetry │
│                                 │ Connection│
│     カメラ映像                   │ Network   │
│     (全画面背景)                 │ RTT       │
│                                 │ Battery   │
│  ┌─────┐                       │ IMU       │
│  │ ↑   │                       │ Roll      │
│  │←■→  │   [Stand][Sit][Stop]  │ Pitch     │
│  │ ↓   │   [Capture][Record]   │ Yaw       │
│  └─────┘                       │           │
└──────────────────────────────────┴───────────┘
   十字ボタン   機能ボタン          テレメトリパネル
```

#### JavaScript の仕組み

**1. コマンド送信** — ボタンを押すと呼ばれる関数：

```javascript
async function sendCmd(cmd) {
    const res = await fetch(`/cmd/${cmd}`, { method: "POST" });
    const data = await res.json();
}
```

**2. ステータス更新** — 1秒ごとに自動ポーリング：

```javascript
setInterval(updateStatus, 1000);  // 1000ms = 1秒ごとに実行
```

`updateStatus()` は `/status` API を呼び出し、取得した JSON データで各 `<span>` の中身を書き換えます。

#### CSS デザインの特徴

- **ダークテーマ**: `background: #000` で暗い配色（ドローン操作UIの標準）
- **グラスモーフィズム**: `backdrop-filter: blur(8px)` + 半透明背景でパネルが浮いて見える
- **タッチ対応**: ボタンに `:active` アニメーションあり（タッチデバイスでも押した感触）

---

## 5. データフロー全体図

```mermaid
sequenceDiagram
    participant User as ユーザー
    participant Browser as ブラウザ
    participant API as FastAPI
    participant Ctrl as Go2Controller
    participant Cam as Go2Camera
    participant Tel as Go2Telemetry
    participant Net as NetworkMonitor
    participant Robot as Go2 ロボット

    Note over User,Robot: ① ページ読み込み
    User->>Browser: アクセス
    Browser->>API: GET /
    API-->>Browser: index.html

    Note over User,Robot: ② 映像ストリーミング開始
    Browser->>API: GET /video_feed
    API->>Cam: mjpeg_generator()
    loop 約30fps
        Cam->>Robot: GetImageSample()
        Robot-->>Cam: 画像データ
        Cam-->>Browser: JPEG フレーム
    end

    Note over User,Robot: ③ 操作コマンド
    User->>Browser: "前進" ボタン押下
    Browser->>API: POST /cmd/forward
    API->>Ctrl: forward()
    Ctrl->>Robot: Move(0.3, 0, 0)
    API-->>Browser: {"ok": true}

    Note over User,Robot: ④ ステータス更新（1秒ごと）
    Browser->>API: GET /status
    API->>Tel: get_status()
    API->>Net: get_status()
    Net->>Robot: ICMP Ping
    Robot-->>Net: Pong
    API-->>Browser: JSON (battery, IMU, RTT, ...)
```

---

## 6. ファイル構成のまとめ

```
go2_webui/
├── app.py                  ← メインサーバー（エントリーポイント）
├── config.py               ← 設定値（速度, NIC名）
├── go2_controller.py       ← ロボット操作（前進, 旋回, 立つ, 座る）
├── go2_camera.py           ← カメラ映像取得 & MJPEGストリーム
├── go2_telemetry.py        ← テレメトリ受信（IMU, バッテリー, モード）
├── network_monitor.py      ← ネットワーク品質監視（Ping）
├── cyclonedds.xml          ← DDS通信設定
├── requirements.txt        ← Python依存パッケージ
├── templates/
│   └── index.html          ← WebUI（HTML + JavaScript）
├── static/
│   └── style.css           ← スタイルシート
└── unitree_sdk2_python/    ← Unitree公式 Python SDK（サブモジュール）
```

---

## 7. 使われている技術の学習ポイント

| 技術 | このプロジェクトでの使い方 | 学習リソース |
|------|--------------------------|-------------|
| **FastAPI** | WebAPIサーバー構築 | [公式ドキュメント](https://fastapi.tiangolo.com/) |
| **DDS / CycloneDDS** | ロボットとのリアルタイム通信 | Eclipse CycloneDDS ドキュメント |
| **OpenCV (cv2)** | 画像デコード・リサイズ・JPEG圧縮 | OpenCV-Python チュートリアル |
| **MJPEG** | 映像ストリーミング方式 | HTTP multipart streaming |
| **スレッド安全 (Lock)** | テレメトリの並行受信 | Python threading モジュール |
| **ICMP Ping** | ネットワーク品質計測 | Linux/macOS ping コマンド |

---

## 8. 発展的な研究方向性

> [!IMPORTANT]
> 以下は、このプロジェクトをベースに卒業論文を発展させるための方向性です。

### 8.1 映像系の発展

| テーマ | 内容 | 難易度 |
|--------|------|--------|
| **WebRTC への移行** | MJPEG → WebRTC にすると遅延が大幅に減少し、音声も送れる | ★★★ |
| **H.264/H.265 ストリーミング** | 圧縮効率の向上 → 帯域幅を節約 | ★★★ |
| **映像遅延の定量評価** | ネットワーク条件ごとの遅延を計測し論文にまとめる | ★★ |
| **画像認識の統合** | YOLOv8 等で物体検出を重畳表示 | ★★★ |

### 8.2 操作性の発展

| テーマ | 内容 | 難易度 |
|--------|------|--------|
| **キーボード操作** | WASD キーで操作可能にする | ★ |
| **ゲームパッド対応** | Gamepad API でPS/Xboxコントローラーに対応 | ★★ |
| **速度のスライダー調整** | UIからリアルタイムに速度を変更 | ★ |
| **経路の記録・再生** | 操作ログを保存し、自動で同じ経路を辿る | ★★★ |

### 8.3 テレメトリ・監視の発展

| テーマ | 内容 | 難易度 |
|--------|------|--------|
| **リアルタイムグラフ** | Chart.js 等でIMU・RTTの時系列グラフを表示 | ★★ |
| **操作ログの記録** | すべてのコマンドとテレメトリを CSV/DB に記録 | ★★ |
| **3D姿勢表示** | Three.js でロボットの姿勢を3Dモデルで可視化 | ★★★ |
| **アラート機能** | バッテリー低下やネットワーク品質低下の警告 | ★ |

### 8.4 システム・アーキテクチャの発展

| テーマ | 内容 | 難易度 |
|--------|------|--------|
| **WebSocket 化** | ステータスのポーリング → WebSocket のプッシュ通知に変更 | ★★ |
| **マルチロボット対応** | 複数のGo2を1つのUIから操作 | ★★★ |
| **クラウド経由の遠隔操作** | インターネット越しに操作可能にする（VPN/WebRTC） | ★★★ |
| **自律制御との連携** | 手動操作と自律ナビゲーションの切り替え | ★★★★ |

### 8.5 論文として評価しやすいテーマ例

1. **「ネットワーク品質が遠隔操縦の操作性に与える影響の定量的評価」**
   - RTT・ジッター・パケットロスと操作タスクの達成時間の相関を分析
   - NetworkMonitor の拡張 + 操作ログの記録が必要

2. **「WebRTC を用いた低遅延テレオペレーションシステムの設計と評価」**
   - MJPEG → WebRTC への移行前後で映像遅延を比較
   - 映像品質とネットワーク帯域のトレードオフを分析

3. **「物体検出を統合したテレオペレーションUIの有用性評価」**
   - YOLO等の物体検出結果を映像に重畳 → 操作者の状況認識が向上するか実験

---

## 9. 現状のコードの改善ポイント

> [!WARNING]
> 以下は現時点のコードで気になる点です。卒論に向けて修正を検討してください。

| 箇所 | 問題 | 改善案 |
|------|------|--------|
| [requirements.txt](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/requirements.txt) | `opencv_python` と `setuptools` が重複して2バージョン記載 | 片方を削除 |
| [app.py L60–63](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/app.py#L60-L63) | `capture` / `record` コマンドが未実装（`print` のみ） | 画像保存・録画機能を実装 |
| [index.html L72](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/templates/index.html#L72) | IMU データ (roll/pitch/yaw) がUIに反映されていない | `updateStatus()` 内でIMU表示を追加 |
| [go2_controller.py](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/go2_controller.py) | エラーハンドリングがなく、`Move()` 失敗時にフロント側に伝わらない | 戻り値チェック + エラーレスポンス |
| [network_monitor.py](file:///Users/asukamiyazaki/Downloads/2_NakaoLab/00_卒論/ソースコード/go2_webui/network_monitor.py) | `/status` を呼ぶたびにPingを実行 → API応答が遅い | バックグラウンドスレッドで定期Ping |

---

> [!TIP]
> このドキュメントについて質問や追加で知りたいことがあれば、気軽にお聞きください。特定のモジュールについてさらに深掘りしたり、発展テーマについて具体的な実装方針を一緒に考えることもできます。
