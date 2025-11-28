# VS Quiz: AR Holographic Trivia

An immersive, gesture-controlled multiplayer trivia game that transforms a simple webcam feed into a futuristic Augmented Reality (AR) experience. Players control holographic interfaces with their hands to answer AI-generated questions, competing in real-time split-screen battles.

## 🚀 Features

*   **Gesture Control:** Uses **MediaPipe** to track hand landmarks. Navigate menus and select answers by hovering your hand in mid-air.
*   **Holographic UI:** A custom rendering engine built in OpenCV layers sci-fi grids, neon buttons, and particle effects over the player's video feed.
*   **AI Content:** Integrated with **OpenAI GPT-4o Mini** to generate infinite trivia questions on the fly.
*   **Visual Effects Engine:** Custom-built VFX system for:
    *   **Chromatic Aberration:** Glitch effects on hover.
    *   **Screen Shake:** Impact feedback on correct answers.
    *   **Lightning Bolts:** Procedural energy effects for streaks.
*   **Multiplayer:** Supports 1-Player or 2-Player Split-Screen modes on a single webcam.

## 🛠️ Tech Stack

*   **Language:** Python 3.12
*   **Computer Vision:** OpenCV, MediaPipe (Hands, Selfie Segmentation)
*   **AI:** OpenAI API
*   **Audio:** Pygame Mixer (Low-latency SFX)
*   **Math/Logic:** NumPy

## 📋 Prerequisites

*   **Python 3.12**
*   **Webcam**
*   **OpenAI API Key**

## ⚙️ Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/arulsj888-debug/vs-quiz-ar-holographic.git
    cd vs-quiz-ar-holographic
    ```

2.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Configuration:**
    *   Create a `.env` file in the root directory:
        ```env
        OPENAI_API_KEY=your_key_here
        ```
    *   Ensure you have sound files (`powerup.mp3`, `powerdown.mp3`, etc.) in the root folder if you want audio.

## 🚀 Usage

1.  **Run the Game:**
    ```bash
    python gamenew.py
    ```

2.  **Controls:**
    *   **Move Hand:** Move cursor.
    *   **Hover:** Hold cursor over a button to select.
    *   **Blast Gesture:** (Streak > 3) Pinch index & pinky to remove wrong answers.

---
**Note:** This is a research prototype demonstrating advanced HCI concepts.