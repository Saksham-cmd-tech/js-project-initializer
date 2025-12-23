# 🚀 JS Project Initializer (Desktop App)

A **cross-platform desktop application** built with **Python + PyQt5** that helps developers quickly scaffold JavaScript projects without remembering complex CLI commands.

This tool automates project setup for popular frameworks like **Vite, Next.js, React, Vue, and Express**, with support for **npm, yarn, and pnpm**, optional libraries, robust error handling, and a clean GUI-based wizard.

---

## 🖼️ Preview
![main](/assets/main.png)
![step2](/assets/step2.png)
![step3](/assets/step3.png)
![step4](/assets/step4.png)


---

## ✨ Features

### 🧱 Supported Frameworks

* **Vite (React template)**
* **Next.js**
* **Create React App**
* **Vue**
* **Express (Node.js backend)**

### 📦 Package Managers

* npm
* yarn
* pnpm

### 📚 Library Management

* Select commonly used libraries from a list
* Add **custom npm packages**
* Automatic installation after project creation

### 🧠 Smart CLI Handling

* Non-interactive project creation (no CLI prompts)
* Safe subprocess execution
* Clean cancellation with full process-tree cleanup
* Automatic timeout handling

### 🛡️ Robust Error Detection

Detects and explains common issues:

* Missing Node.js / npm
* Permission errors
* Network failures
* Invalid project names
* Existing directories
* Package not found errors

### 📊 Progress Tracking

* Weighted progress bar (realistic progress, not fake timers)
* Step-by-step build status
* Live terminal output

### 🖥️ Developer-Friendly UI

* Dark theme
* Wizard-style navigation
* Real-time validation
* Build logs saved automatically

---

## 🖼️ Application Flow

1. **Select Framework & Package Manager**
2. **Configure Project Name & Destination**
3. **Choose Optional Libraries**
4. **Build & Monitor Progress**

---

## 🧰 Tech Stack

* **Python 3.9+**
* **PyQt5**
* **subprocess / signal / threading**
* **Node.js (required at runtime)**

---

## 📋 Requirements

Make sure the following are installed:

* **Python 3.9+**
* **Node.js (LTS recommended)**
* **npm** (comes with Node.js)

Optional:

* `yarn`
* `pnpm`

---

## ⚙️ Installation

### 1️⃣ Clone the Repository

```bash
git clone https://github.com/Saksham-cmd-tech/js-project-initializer.git
cd js-project-initializer
```

### 2️⃣ Install Python Dependencies

```bash
pip install PyQt5
```

### 3️⃣ Run the Application

```bash
python main.py
```

---

## 📝 Build Logs

After each successful or failed build, a log file is created:

```text
<project-folder>/build.log
```

This contains:

* Executed commands
* Full CLI output
* Error details (if any)

---

## 🧪 Validation Rules

Project names follow npm rules:

* Lowercase (unless scoped: `@org/name`)
* Allowed characters: `a-z`, `0-9`, `-`, `_`, `/`, `@`
* Cannot start with `.` or `_`
* Reserved names blocked (`node_modules`, etc.)

---

## ❌ Known Limitations

* Templates are opinionated (e.g., Next.js defaults are fixed)
* No GUI-based template customization (yet)
* Requires internet connection for package installs

---

## 🛠️ Future Improvements (Planned)

* ✅ Framework presets (e.g., React + Tailwind + Router)
* ✅ Save/load custom templates
* ⏳ Plugin system for new frameworks
* ⏳ Built-in Node.js version checker
* ⏳ Cross-platform installer (DMG / EXE / AppImage)

---

## 🤝 Contributing

Contributions are welcome!

1. Fork the repo
2. Create a feature branch
3. Make changes with clear commits
4. Open a Pull Request

---

## 📄 License

MIT License
You’re free to use, modify, and distribute this project.

---

## ❤️ Motivation

> *“I kept forgetting CLI commands while starting new projects…
> so I built a tool that remembers them for me.”*

---
