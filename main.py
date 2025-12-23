import sys
import os
import platform
import subprocess
import json
import signal
import re
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QComboBox, QLineEdit, 
                             QPushButton, QTextEdit, QCheckBox, QMessageBox,
                             QStackedWidget, QProgressBar, QFileDialog, QScrollArea,
                             QFrame)
from PyQt5.QtCore import QThread, pyqtSignal, Qt, QProcess
from PyQt5.QtGui import QFont, QPalette, QColor


# ============================================================================
# FRAMEWORK CONFIGURATION REGISTRY
# ============================================================================

class FrameworkConfig:
    """Configuration for a specific framework's project creation"""
    
    def __init__(self, name: str, commands_builder):
        self.name = name
        self.commands_builder = commands_builder
        self.estimated_duration = 100  # Base duration in seconds
    
    def get_commands(self, project_name: str, project_path: str, base_path: str, 
                     pm: str, libraries: List[str]) -> List[Dict]:
        """Generate framework-specific commands"""
        return self.commands_builder(project_name, project_path, base_path, pm, libraries)


def vite_commands(project_name: str, project_path: str, base_path: str, 
                  pm: str, libraries: List[str]) -> List[Dict]:
    """Generate Vite project creation commands"""
    commands = []
    
    # Create project - use environment variable to skip prompts
    env = os.environ.copy()
    env['CI'] = 'true'  # Prevents interactive prompts
    
    cmd_parts = [pm, 'create', 'vite@latest', project_name, '--', '--template', 'react']
    commands.append({
        'cmd': cmd_parts,
        'cwd': base_path,
        'shell': False,
        'env': env,
        'weight': 2,
        'description': 'Creating Vite project'
    })
    
    # Install dependencies
    install_cmd = ['npm', 'install'] if pm == 'npm' else [pm, 'install']
    commands.append({
        'cmd': install_cmd,
        'cwd': project_path,
        'shell': False,
        'weight': 8,
        'description': 'Installing dependencies'
    })
    
    return commands


def nextjs_commands(project_name: str, project_path: str, base_path: str, 
                    pm: str, libraries: List[str]) -> List[Dict]:
    """Generate Next.js project creation commands"""
    # Use environment variables to skip all prompts
    env = os.environ.copy()
    env['CI'] = 'true'
    
    commands = [{
        'cmd': ['npx', 'create-next-app@latest', project_name, 
                '--typescript', '--no-eslint', '--tailwind', 
                '--no-src-dir', '--app', '--import-alias', '@/*'],
        'cwd': base_path,
        'shell': False,
        'env': env,
        'weight': 10,
        'description': 'Creating Next.js project with default settings'
    }]
    
    return commands


def react_commands(project_name: str, project_path: str, base_path: str, 
                   pm: str, libraries: List[str]) -> List[Dict]:
    """Generate React project creation commands"""
    commands = [{
        'cmd': ['npx', 'create-react-app', project_name],
        'cwd': base_path,
        'shell': False,
        'weight': 10,
        'description': 'Creating React project'
    }]
    
    return commands


def vue_commands(project_name: str, project_path: str, base_path: str, 
                 pm: str, libraries: List[str]) -> List[Dict]:
    """Generate Vue project creation commands"""
    commands = []
    
    # Use --default flag to skip prompts
    env = os.environ.copy()
    env['CI'] = 'true'
    
    cmd_parts = [pm, 'create', 'vue@latest', project_name, '--', '--default']
    commands.append({
        'cmd': cmd_parts,
        'cwd': base_path,
        'shell': False,
        'env': env,
        'weight': 2,
        'description': 'Creating Vue project'
    })
    
    install_cmd = ['npm', 'install'] if pm == 'npm' else [pm, 'install']
    commands.append({
        'cmd': install_cmd,
        'cwd': project_path,
        'shell': False,
        'weight': 8,
        'description': 'Installing dependencies'
    })
    
    return commands


def express_commands(project_name: str, project_path: str, base_path: str, 
                     pm: str, libraries: List[str]) -> List[Dict]:
    """Generate Express Node project creation commands"""
    commands = []
    
    # Create directory first
    Path(project_path).mkdir(parents=True, exist_ok=True)
    
    # Initialize package.json
    init_cmd = ['npm', 'init', '-y'] if pm == 'npm' else [pm, 'init', '-y']
    commands.append({
        'cmd': init_cmd,
        'cwd': project_path,
        'shell': False,
        'weight': 1,
        'description': 'Initializing Node.js project'
    })
    
    # Install Express
    install_cmd = ['npm', 'install', 'express'] if pm == 'npm' else [pm, 'add', 'express']
    commands.append({
        'cmd': install_cmd,
        'cwd': project_path,
        'shell': False,
        'weight': 5,
        'description': 'Installing Express'
    })
    
    return commands


# Framework registry
FRAMEWORKS = {
    "Vite": FrameworkConfig("Vite", vite_commands),
    "Next.js": FrameworkConfig("Next.js", nextjs_commands),
    "React": FrameworkConfig("React", react_commands),
    "Vue": FrameworkConfig("Vue", vue_commands),
    "Express Node": FrameworkConfig("Express Node", express_commands)
}


# ============================================================================
# ERROR DETECTION AND HANDLING
# ============================================================================

class BuildError:
    """Represents a detected build error with user-friendly message"""
    
    def __init__(self, error_type: str, message: str, solution: str):
        self.error_type = error_type
        self.message = message
        self.solution = solution
    
    def format_message(self) -> str:
        return f"{self.message}\n\n💡 Solution: {self.solution}"


class ErrorDetector:
    """Detects common errors from command output"""
    
    ERROR_PATTERNS = [
        (r"command not found|is not recognized", 
         BuildError("COMMAND_NOT_FOUND", 
                   "Required command not found",
                   "Ensure Node.js and npm are installed and in your PATH")),
        
        (r"EACCES|permission denied", 
         BuildError("PERMISSION_ERROR",
                   "Permission denied",
                   "Run as administrator or check folder permissions")),
        
        (r"ENOENT|no such file or directory",
         BuildError("PATH_ERROR",
                   "File or directory not found",
                   "Check that the destination path exists and is accessible")),
        
        (r"ENOTDIR",
         BuildError("NOT_DIRECTORY",
                   "Path is not a directory",
                   "Ensure the destination path points to a folder, not a file")),
        
        (r"network|fetch failed|ETIMEDOUT|ENOTFOUND",
         BuildError("NETWORK_ERROR",
                   "Network connection failed",
                   "Check your internet connection and try again")),
        
        (r"EEXIST.*already exists",
         BuildError("EXISTS_ERROR",
                   "Project already exists",
                   "Choose a different project name or delete the existing folder")),
        
        (r"npm ERR!.*code E(?:404|403)",
         BuildError("PACKAGE_ERROR",
                   "Package not found or access denied",
                   "Verify the package name is correct and publicly available")),
    ]
    
    @classmethod
    def detect_error(cls, output: str) -> Optional[BuildError]:
        """Detect errors from command output"""
        output_lower = output.lower()
        
        for pattern, error in cls.ERROR_PATTERNS:
            if re.search(pattern, output_lower, re.IGNORECASE):
                return error
        
        return None


# ============================================================================
# COMMAND WORKER - IMPROVED PROCESS HANDLING
# ============================================================================

class CommandWorker(QThread):
    """Worker thread for executing build commands with robust error handling"""
    
    output_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)
    progress_signal = pyqtSignal(int)
    
    def __init__(self, framework: str, project_name: str, libraries: List[str], 
                 base_path: str, package_manager: str):
        super().__init__()
        self.framework = framework
        self.project_name = project_name
        self.libraries = libraries
        self.base_path = base_path
        self.package_manager = package_manager
        self.process = None
        self.should_stop = False
        self.accumulated_output = []
        
    def run(self):
        """Execute build commands with proper error handling"""
        try:
            commands = self._build_command_list()
            total_weight = sum(cmd['weight'] for cmd in commands)
            accumulated_weight = 0
            
            for cmd_info in commands:
                if self.should_stop:
                    self._cleanup_process()
                    self.finished_signal.emit(False, "Build cancelled by user")
                    return
                
                # Display command description
                desc = cmd_info.get('description', 'Running command')
                self.output_signal.emit(f"\n{'='*70}\n")
                self.output_signal.emit(f"📦 {desc}...\n")
                self.output_signal.emit(f"{'='*70}\n")
                
                # Execute command
                success, error_msg = self._execute_command(cmd_info)
                
                if not success:
                    # Detect specific error type
                    detected_error = ErrorDetector.detect_error('\n'.join(self.accumulated_output))
                    if detected_error:
                        error_msg = detected_error.format_message()
                    
                    self.finished_signal.emit(False, error_msg)
                    return
                
                # Update progress based on command weight
                accumulated_weight += cmd_info['weight']
                progress = int((accumulated_weight / total_weight) * 100)
                self.progress_signal.emit(min(progress, 99))  # Keep 100% for completion
            
            # All commands successful
            self._save_build_log()
            self.progress_signal.emit(100)
            self.finished_signal.emit(True, 
                f"✅ Project '{self.project_name}' created successfully!")
            
        except Exception as e:
            self.finished_signal.emit(False, f"Unexpected error: {str(e)}")
    
    def _execute_command(self, cmd_info: Dict) -> Tuple[bool, str]:
        """Execute a single command with timeout and error handling"""
        try:
            cmd = cmd_info['cmd']
            cwd = cmd_info.get('cwd', self.base_path)
            shell = cmd_info.get('shell', False)
            env = cmd_info.get('env', None)
            timeout = cmd_info.get('timeout', 300)  # 5 minute default timeout
            
            # Display command (safely)
            cmd_str = ' '.join(cmd) if isinstance(cmd, list) else cmd
            self.output_signal.emit(f"$ {cmd_str}\n\n")
            
            # Start process with proper configuration
            startupinfo = None
            if platform.system() == 'Windows':
                # Prevent console window popup on Windows
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            
            self.process = subprocess.Popen(
                cmd,
                shell=shell,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,  # No stdin to prevent hangs
                cwd=cwd,
                env=env,
                text=True,
                bufsize=1,
                universal_newlines=True,
                startupinfo=startupinfo,
                # Create new process group for clean termination
                preexec_fn=None if platform.system() == 'Windows' else os.setsid
            )
            
            # Read output line by line
            for line in iter(self.process.stdout.readline, ''):
                if self.should_stop:
                    self._cleanup_process()
                    return False, "Build cancelled by user"
                
                if line:
                    clean_line = line.rstrip()
                    self.output_signal.emit(line)
                    self.accumulated_output.append(clean_line)
            
            # Wait for process completion
            return_code = self.process.wait(timeout=timeout)
            
            if return_code != 0:
                return False, f"Command failed with exit code {return_code}"
            
            return True, ""
            
        except subprocess.TimeoutExpired:
            self._cleanup_process()
            return False, f"Command timed out after {timeout} seconds"
        
        except FileNotFoundError:
            return False, f"Command not found. Ensure Node.js and npm are installed."
        
        except Exception as e:
            return False, f"Error executing command: {str(e)}"
    
    def _cleanup_process(self):
        """Properly terminate process and all children"""
        if not self.process:
            return
        
        try:
            if platform.system() == 'Windows':
                # On Windows, use taskkill to kill process tree
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.process.pid)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                # On Unix, kill the process group
                os.killpg(os.getpgid(self.process.pid), signal.SIGTERM)
            
            # Give it a moment to terminate gracefully
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                # Force kill if needed
                if platform.system() != 'Windows':
                    os.killpg(os.getpgid(self.process.pid), signal.SIGKILL)
        except:
            pass  # Process already terminated
    
    def stop(self):
        """Request worker to stop"""
        self.should_stop = True
        self._cleanup_process()
    
    def _build_command_list(self) -> List[Dict]:
        """Build complete command list including libraries"""
        project_path = os.path.join(self.base_path, self.project_name)
        pm = self.package_manager.lower()
        
        # Get framework-specific commands
        framework_config = FRAMEWORKS.get(self.framework)
        if not framework_config:
            raise ValueError(f"Unknown framework: {self.framework}")
        
        commands = framework_config.get_commands(
            self.project_name, project_path, self.base_path, pm, self.libraries
        )
        
        # Add library installation if needed
        if self.libraries:
            lib_cmd = self._build_library_install_command(pm, self.libraries)
            commands.append({
                'cmd': lib_cmd,
                'cwd': project_path,
                'shell': False,
                'weight': len(self.libraries) * 0.5,  # Weight by number of libraries
                'description': f'Installing {len(self.libraries)} additional libraries'
            })
        
        return commands
    
    def _build_library_install_command(self, pm: str, libraries: List[str]) -> List[str]:
        """Build package manager command for installing libraries"""
        if pm == 'npm':
            return ['npm', 'install'] + libraries
        elif pm == 'yarn':
            return ['yarn', 'add'] + libraries
        else:  # pnpm
            return ['pnpm', 'add'] + libraries
    
    def _save_build_log(self):
        """Save build output to log file"""
        try:
            project_path = os.path.join(self.base_path, self.project_name)
            log_file = os.path.join(project_path, 'build.log')
            
            with open(log_file, 'w', encoding='utf-8') as f:
                f.write('\n'.join(self.accumulated_output))
        except Exception as e:
            self.output_signal.emit(f"\n⚠️  Could not save build log: {str(e)}\n")


# ============================================================================
# VALIDATION UTILITIES
# ============================================================================

class ProjectValidator:
    """Validates project configuration"""
    
    @staticmethod
    def validate_project_name(name: str) -> Tuple[bool, str]:
        """Validate project name according to npm naming rules"""
        if not name:
            return False, "Project name cannot be empty"
        
        if len(name) > 214:
            return False, "Project name must be less than 214 characters"
        
        if name.startswith('.') or name.startswith('_'):
            return False, "Project name cannot start with '.' or '_'"
        
        if not re.match(r'^[a-z0-9@/_-]+$', name, re.IGNORECASE):
            return False, "Project name can only contain letters, numbers, hyphens, underscores, @, and /"
        
        if name != name.lower() and '@' not in name:
            return False, "Project name should be lowercase (scoped packages like @org/name are allowed)"
        
        reserved = ['node_modules', 'favicon.ico']
        if name in reserved:
            return False, f"'{name}' is a reserved name"
        
        return True, ""
    
    @staticmethod
    def check_directory_writable(path: str) -> Tuple[bool, str]:
        """Check if directory exists and is writable"""
        if not os.path.exists(path):
            return False, "Directory does not exist"
        
        if not os.path.isdir(path):
            return False, "Path is not a directory"
        
        if not os.access(path, os.W_OK):
            return False, "Directory is not writable"
        
        return True, ""


# ============================================================================
# MAIN WINDOW
# ============================================================================

class WizardWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.config_file = os.path.join(os.path.expanduser("~"), '.js_project_gen_config.json')
        self.config = self._load_config()
        self.selected_path = self.config.get('last_path', os.path.expanduser("~"))
        self.selected_framework = None
        self.project_name = ""
        self.selected_libraries = []
        self.all_libraries = [
            "lucide-react", "express", "tailwindcss", "react-router-dom",
            "axios", "lodash", "moment", "dotenv", "cors", "mongoose"
        ]
        self.custom_libraries = []
        
        self.node_available = False
        self.npm_available = False
        
        self._init_ui()
        self._apply_theme()
        self._check_requirements()
        
    def _load_config(self) -> Dict:
        """Load user configuration from file"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Could not load config: {e}")
        return {}
    
    def _save_config(self):
        """Save user configuration to file"""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            print(f"Could not save config: {e}")
        
    def _init_ui(self):
        """Initialize UI components"""
        self.setWindowTitle("JS Project Initializer")
        self.setGeometry(100, 100, 800, 650)
        self.setMinimumSize(750, 600)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Header
        header = self._create_header()
        main_layout.addWidget(header)
        
        # Separator
        main_layout.addWidget(self._create_separator())
        
        # Pages
        self.stacked_widget = QStackedWidget()
        self.stacked_widget.addWidget(self._create_page1())
        self.stacked_widget.addWidget(self._create_page2())
        self.stacked_widget.addWidget(self._create_page3())
        self.stacked_widget.addWidget(self._create_page4())
        main_layout.addWidget(self.stacked_widget)
        
        # Footer
        main_layout.addWidget(self._create_separator())
        footer = self._create_footer()
        main_layout.addWidget(footer)
        
    def _create_header(self) -> QWidget:
        """Create application header"""
        header = QWidget()
        header.setFixedHeight(60)
        header.setObjectName("header")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(20, 15, 20, 15)
        
        title = QLabel("JS Project Initializer")
        title.setFont(QFont("Segoe UI", 14, QFont.DemiBold))
        layout.addWidget(title)
        layout.addStretch()
        
        self.step_label = QLabel("1/4")
        self.step_label.setFont(QFont("Segoe UI", 10))
        self.step_label.setStyleSheet("color: #888;")
        layout.addWidget(self.step_label)
        
        return header
    
    def _create_separator(self) -> QFrame:
        """Create horizontal separator line"""
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setFixedHeight(1)
        separator.setStyleSheet("background-color: #2a2a2a;")
        return separator
    
    def _create_footer(self) -> QWidget:
        """Create navigation footer"""
        footer = QWidget()
        footer.setFixedHeight(65)
        footer.setObjectName("footer")
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(20, 12, 20, 12)
        
        self.back_button = QPushButton("← Back")
        self.back_button.setMinimumWidth(90)
        self.back_button.setFixedHeight(36)
        self.back_button.setObjectName("backButton")
        self.back_button.clicked.connect(self._go_back)
        self.back_button.setEnabled(False)
        
        self.next_button = QPushButton("Next →")
        self.next_button.setMinimumWidth(90)
        self.next_button.setFixedHeight(36)
        self.next_button.setObjectName("nextButton")
        self.next_button.clicked.connect(self._go_next)
        self.next_button.setEnabled(False)
        
        layout.addStretch()
        layout.addWidget(self.back_button)
        layout.addSpacing(10)
        layout.addWidget(self.next_button)
        
        return footer
    
    def _create_page1(self) -> QWidget:
        """Page 1: Framework selection"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(8)
        
        title = QLabel("Select Framework")
        title.setFont(QFont("Segoe UI", 13, QFont.DemiBold))
        layout.addWidget(title)
        
        desc = QLabel("Choose the framework for your project")
        desc.setFont(QFont("Segoe UI", 9))
        desc.setStyleSheet("color: #888;")
        layout.addWidget(desc)
        
        layout.addSpacing(20)
        
        self.framework_combo = QComboBox()
        self.framework_combo.addItem("Select framework...")
        self.framework_combo.addItems(list(FRAMEWORKS.keys()))
        self.framework_combo.setFixedHeight(38)
        self.framework_combo.currentIndexChanged.connect(self._on_framework_changed)
        self.framework_combo.setFont(QFont("Segoe UI", 9))
        layout.addWidget(self.framework_combo)
        
        layout.addSpacing(15)
        
        pm_label = QLabel("Package Manager")
        pm_label.setFont(QFont("Segoe UI", 9))
        pm_label.setStyleSheet("color: #888;")
        layout.addWidget(pm_label)
        
        self.package_manager_combo = QComboBox()
        self.package_manager_combo.addItems(["npm", "yarn", "pnpm"])
        self.package_manager_combo.setFixedHeight(38)
        self.package_manager_combo.setFont(QFont("Segoe UI", 9))
        layout.addWidget(self.package_manager_combo)
        
        layout.addStretch()
        return page
    
    def _create_page2(self) -> QWidget:
        """Page 2: Project configuration"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(8)
        
        title = QLabel("Project Configuration")
        title.setFont(QFont("Segoe UI", 13, QFont.DemiBold))
        layout.addWidget(title)
        
        desc = QLabel("Set project name and destination")
        desc.setFont(QFont("Segoe UI", 9))
        desc.setStyleSheet("color: #888;")
        layout.addWidget(desc)
        
        layout.addSpacing(20)
        
        name_label = QLabel("Project Name")
        name_label.setFont(QFont("Segoe UI", 9))
        name_label.setStyleSheet("color: #888;")
        layout.addWidget(name_label)
        
        self.project_name_input = QLineEdit()
        self.project_name_input.setPlaceholderText("my-awesome-project")
        self.project_name_input.setFixedHeight(38)
        self.project_name_input.textChanged.connect(self._validate_page2)
        self.project_name_input.setFont(QFont("Segoe UI", 9))
        layout.addWidget(self.project_name_input)
        
        # Validation feedback label
        self.name_validation_label = QLabel("")
        self.name_validation_label.setFont(QFont("Segoe UI", 8))
        self.name_validation_label.setStyleSheet("color: #e74c3c;")
        self.name_validation_label.setWordWrap(True)
        layout.addWidget(self.name_validation_label)
        
        layout.addSpacing(15)
        
        path_label = QLabel("Destination Folder")
        path_label.setFont(QFont("Segoe UI", 9))
        path_label.setStyleSheet("color: #888;")
        layout.addWidget(path_label)
        
        path_layout = QHBoxLayout()
        path_layout.setSpacing(8)
        
        self.path_display = QLineEdit()
        self.path_display.setText(self.selected_path)
        self.path_display.setReadOnly(True)
        self.path_display.setFixedHeight(38)
        self.path_display.setFont(QFont("Segoe UI", 9))
        path_layout.addWidget(self.path_display)
        
        self.browse_button = QPushButton("Browse")
        self.browse_button.setFixedHeight(38)
        self.browse_button.setFixedWidth(80)
        self.browse_button.setObjectName("browseButton")
        self.browse_button.clicked.connect(self._browse_path)
        self.browse_button.setFont(QFont("Segoe UI", 9))
        path_layout.addWidget(self.browse_button)
        
        layout.addLayout(path_layout)
        layout.addStretch()
        
        return page
    
    def _create_page3(self) -> QWidget:
        """Page 3: Library selection"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(8)
        
        title = QLabel("Optional Libraries")
        title.setFont(QFont("Segoe UI", 13, QFont.DemiBold))
        layout.addWidget(title)
        
        desc = QLabel("Select additional packages to install")
        desc.setFont(QFont("Segoe UI", 9))
        desc.setStyleSheet("color: #888;")
        layout.addWidget(desc)
        
        layout.addSpacing(15)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search libraries...")
        self.search_input.setFixedHeight(36)
        self.search_input.textChanged.connect(self._filter_libraries)
        self.search_input.setFont(QFont("Segoe UI", 9))
        layout.addWidget(self.search_input)
        
        layout.addSpacing(8)
        
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.NoFrame)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setSpacing(6)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        
        self.library_checkboxes = {}
        for lib in self.all_libraries:
            checkbox = QCheckBox(lib)
            checkbox.setFont(QFont("Segoe UI", 9))
            checkbox.setFixedHeight(28)
            self.library_checkboxes[lib] = checkbox
            scroll_layout.addWidget(checkbox)
        
        scroll_layout.addStretch()
        scroll_area.setWidget(scroll_widget)
        layout.addWidget(scroll_area)
        
        layout.addSpacing(10)
        
        custom_layout = QHBoxLayout()
        custom_layout.setSpacing(8)
        
        self.custom_lib_input = QLineEdit()
        self.custom_lib_input.setPlaceholderText("Add custom package...")
        self.custom_lib_input.setFixedHeight(36)
        self.custom_lib_input.returnPressed.connect(self._add_custom_library)
        self.custom_lib_input.setFont(QFont("Segoe UI", 9))
        custom_layout.addWidget(self.custom_lib_input)
        
        self.add_custom_button = QPushButton("Add")
        self.add_custom_button.setFixedHeight(36)
        self.add_custom_button.setFixedWidth(70)
        self.add_custom_button.setObjectName("addButton")
        self.add_custom_button.clicked.connect(self._add_custom_library)
        self.add_custom_button.setFont(QFont("Segoe UI", 9))
        custom_layout.addWidget(self.add_custom_button)
        
        layout.addLayout(custom_layout)
        
        layout.addSpacing(10)
        
        added_label = QLabel("Custom Packages Added:")
        added_label.setFont(QFont("Segoe UI", 9))
        added_label.setStyleSheet("color: #888;")
        layout.addWidget(added_label)
        
        self.added_libs_display = QLabel("None")
        self.added_libs_display.setWordWrap(True)
        self.added_libs_display.setMinimumHeight(40)
        self.added_libs_display.setMaximumHeight(100)
        self.added_libs_display.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.added_libs_display.setStyleSheet("""
            background-color: #252525;
            border: 1px solid #333;
            border-radius: 4px;
            padding: 8px;
            color: #888;
        """)
        self.added_libs_display.setFont(QFont("Segoe UI", 9))
        layout.addWidget(self.added_libs_display)
        
        return page
    
    def _create_page4(self) -> QWidget:
        """Page 4: Build execution"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(8)
        
        title = QLabel("Build Project")
        title.setFont(QFont("Segoe UI", 13, QFont.DemiBold))
        layout.addWidget(title)
        
        desc = QLabel("Execute build commands and monitor progress")
        desc.setFont(QFont("Segoe UI", 9))
        desc.setStyleSheet("color: #888;")
        layout.addWidget(desc)
        
        layout.addSpacing(15)
        
        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)
        
        self.start_button = QPushButton("Start Build")
        self.start_button.setFixedHeight(38)
        self.start_button.setFixedWidth(110)
        self.start_button.setObjectName("startButton")
        self.start_button.clicked.connect(self._start_build)
        self.start_button.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
        button_layout.addWidget(self.start_button)
        
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setFixedHeight(38)
        self.cancel_button.setFixedWidth(80)
        self.cancel_button.setObjectName("cancelButton")
        self.cancel_button.clicked.connect(self._cancel_build)
        self.cancel_button.setEnabled(False)
        self.cancel_button.setFont(QFont("Segoe UI", 9))
        button_layout.addWidget(self.cancel_button)
        
        self.open_folder_button = QPushButton("Open Folder")
        self.open_folder_button.setFixedHeight(38)
        self.open_folder_button.setFixedWidth(110)
        self.open_folder_button.setObjectName("openButton")
        self.open_folder_button.clicked.connect(self._open_project_folder)
        self.open_folder_button.setVisible(False)
        self.open_folder_button.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
        button_layout.addWidget(self.open_folder_button)
        
        button_layout.addStretch()
        layout.addLayout(button_layout)
        
        layout.addSpacing(8)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)
        
        layout.addSpacing(15)
        
        self.console_output = QTextEdit()
        self.console_output.setReadOnly(True)
        console_font = QFont("Consolas", 8)
        if console_font.family() != "Consolas":
            console_font = QFont("Courier New", 8)
        self.console_output.setFont(console_font)
        layout.addWidget(self.console_output)
        
        return page
    
    def _apply_theme(self):
        """Apply dark theme styling"""
        theme = """
            QMainWindow, QWidget {
                background-color: #1a1a1a;
                color: #e0e0e0;
            }
            QWidget#header, QWidget#footer {
                background-color: #1f1f1f;
            }
            QLabel {
                color: #e0e0e0;
                background-color: transparent;
            }
            QLineEdit {
                border: 1px solid #333;
                border-radius: 4px;
                padding: 0 10px;
                background-color: #252525;
                color: #e0e0e0;
                selection-background-color: #0d7377;
            }
            QLineEdit:focus {
                border: 1px solid #0d7377;
            }
            QLineEdit:read-only {
                background-color: #1f1f1f;
                color: #888;
            }
            QComboBox {
                border: 1px solid #333;
                border-radius: 4px;
                padding: 0 10px;
                background-color: #252525;
                color: #e0e0e0;
            }
            QComboBox:focus {
                border: 1px solid #0d7377;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid #888;
                margin-right: 5px;
            }
            QComboBox QAbstractItemView {
                background-color: #252525;
                color: #e0e0e0;
                selection-background-color: #0d7377;
                selection-color: #ffffff;
                border: 1px solid #333;
                outline: none;
            }
            QPushButton {
                border: none;
                border-radius: 4px;
                padding: 0 16px;
                background-color: #2a2a2a;
                color: #e0e0e0;
            }
            QPushButton:hover {
                background-color: #333;
            }
            QPushButton:pressed {
                background-color: #222;
            }
            QPushButton:disabled {
                background-color: #1f1f1f;
                color: #555;
            }
            QPushButton#nextButton, QPushButton#startButton, QPushButton#openButton {
                background-color: #0d7377;
                color: #ffffff;
            }
            QPushButton#nextButton:hover, QPushButton#startButton:hover, QPushButton#openButton:hover {
                background-color: #0a5a5d;
            }
            QPushButton#nextButton:pressed, QPushButton#startButton:pressed, QPushButton#openButton:pressed {
                background-color: #084648;
            }
            QPushButton#nextButton:disabled, QPushButton#startButton:disabled {
                background-color: #1f1f1f;
                color: #555;
            }
            QPushButton#cancelButton {
                background-color: #8b2e2e;
                color: #ffffff;
            }
            QPushButton#cancelButton:hover {
                background-color: #a03535;
            }
            QPushButton#backButton, QPushButton#browseButton, QPushButton#addButton {
                background-color: #2a2a2a;
                color: #e0e0e0;
            }
            QPushButton#backButton:hover, QPushButton#browseButton:hover, QPushButton#addButton:hover {
                background-color: #333;
            }
            QTextEdit {
                border: 1px solid #333;
                border-radius: 4px;
                background-color: #0d0d0d;
                color: #0f0;
                padding: 8px;
            }
            QCheckBox {
                spacing: 8px;
                color: #e0e0e0;
                background-color: transparent;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border: 1px solid #444;
                border-radius: 3px;
                background-color: #252525;
            }
            QCheckBox::indicator:hover {
                border: 1px solid #0d7377;
            }
            QCheckBox::indicator:checked {
                background-color: #0d7377;
                border: 1px solid #0d7377;
            }
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QScrollBar:vertical {
                border: none;
                background-color: #1a1a1a;
                width: 10px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background-color: #333;
                min-height: 30px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #444;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QProgressBar {
                border: none;
                background-color: #252525;
                border-radius: 3px;
            }
            QProgressBar::chunk {
                background-color: #0d7377;
                border-radius: 3px;
            }
        """
        self.setStyleSheet(theme)
    
    def _check_requirements(self):
        """Check if required tools are installed"""
        self.node_available = self._check_command("node --version")
        self.npm_available = self._check_command("npm --version")
        
        if not self.node_available or not self.npm_available:
            missing = []
            if not self.node_available:
                missing.append("Node.js")
            if not self.npm_available:
                missing.append("npm")
            
            error_msg = f"❌ Required tools not found: {', '.join(missing)}\n\n"
            error_msg += "Please install Node.js and npm before using this application.\n\n"
            error_msg += "Download from: https://nodejs.org/"
            
            QMessageBox.critical(self, "Requirements Not Met", error_msg)
            
            self.framework_combo.setEnabled(False)
            self.next_button.setEnabled(False)
    
    def _check_command(self, command: str) -> bool:
        """Check if a command is available"""
        try:
            result = subprocess.run(
                command,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=5
            )
            return result.returncode == 0
        except:
            return False
    
    def _on_framework_changed(self, index: int):
        """Handle framework selection change"""
        if index > 0:
            self.selected_framework = self.framework_combo.currentText()
            self.next_button.setEnabled(True)
        else:
            self.selected_framework = None
            self.next_button.setEnabled(False)
    
    def _validate_page2(self):
        """Validate project name and enable/disable next button"""
        project_name = self.project_name_input.text().strip()
        
        valid, error_msg = ProjectValidator.validate_project_name(project_name)
        
        if valid:
            self.name_validation_label.setText("")
            self.next_button.setEnabled(True)
        else:
            self.name_validation_label.setText(error_msg)
            self.next_button.setEnabled(False)
    
    def _browse_path(self):
        """Open directory browser"""
        directory = QFileDialog.getExistingDirectory(
            self,
            "Select Destination Folder",
            self.selected_path,
            QFileDialog.ShowDirsOnly | QFileDialog.DontResolveSymlinks
        )
        
        if directory:
            self.selected_path = directory
            self.path_display.setText(directory)
            self.config['last_path'] = directory
            self._save_config()
    
    def _filter_libraries(self, text: str):
        """Filter library checkboxes based on search text"""
        search_text = text.lower()
        for lib, checkbox in self.library_checkboxes.items():
            checkbox.setVisible(search_text in lib.lower() or not search_text)
    
    def _add_custom_library(self):
        """Add a custom library to the list"""
        lib_name = self.custom_lib_input.text().strip()
        
        if not lib_name:
            return
        
        if lib_name in self.all_libraries or lib_name in self.custom_libraries:
            QMessageBox.warning(self, "Duplicate", 
                              f"'{lib_name}' is already in the list.")
            return
        
        self.custom_libraries.append(lib_name)
        
        checkbox = QCheckBox(lib_name)
        checkbox.setFont(QFont("Segoe UI", 9))
        checkbox.setFixedHeight(28)
        checkbox.setChecked(True)
        
        self.library_checkboxes[lib_name] = checkbox
        
        # Add to scroll area
        scroll_area = self.stacked_widget.widget(2).findChild(QScrollArea)
        if scroll_area:
            scroll_widget = scroll_area.widget()
            scroll_layout = scroll_widget.layout()
            scroll_layout.insertWidget(scroll_layout.count() - 1, checkbox)
        
        self._update_added_libs_display()
        self.custom_lib_input.clear()
    
    def _update_added_libs_display(self):
        """Update the display of added custom libraries"""
        if self.custom_libraries:
            display_text = ", ".join(self.custom_libraries)
            self.added_libs_display.setText(display_text)
            self.added_libs_display.setStyleSheet("""
                background-color: #252525;
                border: 1px solid #0d7377;
                border-radius: 4px;
                padding: 8px;
                color: #0d7377;
            """)
        else:
            self.added_libs_display.setText("None")
            self.added_libs_display.setStyleSheet("""
                background-color: #252525;
                border: 1px solid #333;
                border-radius: 4px;
                padding: 8px;
                color: #888;
            """)
    
    def _go_next(self):
        """Navigate to next page"""
        current_index = self.stacked_widget.currentIndex()
        
        if current_index == 0:
            self.stacked_widget.setCurrentIndex(1)
            self.step_label.setText("2/4")
            self.back_button.setEnabled(True)
            self._validate_page2()
            
        elif current_index == 1:
            project_name = self.project_name_input.text().strip()
            project_path = os.path.join(self.selected_path, project_name)
            
            if os.path.exists(project_path):
                reply = QMessageBox.question(
                    self, "Directory Exists",
                    f"A directory named '{project_name}' already exists.\n\nContinue anyway?",
                    QMessageBox.Yes | QMessageBox.No
                )
                if reply == QMessageBox.No:
                    return
            
            self.project_name = project_name
            self.stacked_widget.setCurrentIndex(2)
            self.step_label.setText("3/4")
            self.next_button.setEnabled(True)
            
        elif current_index == 2:
            self.stacked_widget.setCurrentIndex(3)
            self.step_label.setText("4/4")
            self.next_button.setEnabled(False)
            self.next_button.setVisible(False)
            self.back_button.setEnabled(True)
    
    def _go_back(self):
        """Navigate to previous page"""
        current_index = self.stacked_widget.currentIndex()
        
        if current_index == 1:
            self.stacked_widget.setCurrentIndex(0)
            self.step_label.setText("1/4")
            self.back_button.setEnabled(False)
            self.next_button.setEnabled(self.selected_framework is not None)
            
        elif current_index == 2:
            self.stacked_widget.setCurrentIndex(1)
            self.step_label.setText("2/4")
            self._validate_page2()
            
        elif current_index == 3:
            self.stacked_widget.setCurrentIndex(2)
            self.step_label.setText("3/4")
            self.next_button.setEnabled(True)
            self.next_button.setVisible(True)
    
    def _start_build(self):
        """Start the build process"""
        self.selected_libraries = [
            lib for lib, checkbox in self.library_checkboxes.items() 
            if checkbox.isChecked()
        ]
        
        self.console_output.clear()
        self.console_output.append("=" * 70)
        self.console_output.append(f"🚀 Creating {self.selected_framework} project: {self.project_name}")
        self.console_output.append(f"📁 Destination: {self.selected_path}")
        self.console_output.append(f"📦 Package Manager: {self.package_manager_combo.currentText()}")
        if self.selected_libraries:
            self.console_output.append(f"📚 Libraries: {', '.join(self.selected_libraries)}")
        self.console_output.append("=" * 70)
        
        # Disable UI during build
        self.start_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.back_button.setEnabled(False)
        self.progress_bar.setValue(0)
        self.open_folder_button.setVisible(False)
        
        # Start worker
        package_manager = self.package_manager_combo.currentText()
        self.worker = CommandWorker(
            self.selected_framework, 
            self.project_name, 
            self.selected_libraries, 
            self.selected_path,
            package_manager
        )
        self.worker.output_signal.connect(self._append_output)
        self.worker.finished_signal.connect(self._on_build_finished)
        self.worker.progress_signal.connect(self._update_progress)
        self.worker.start()
    
    def _cancel_build(self):
        """Cancel the running build"""
        if self.worker:
            self.console_output.append("\n⚠️  Cancelling build...\n")
            self.worker.stop()
            self.cancel_button.setEnabled(False)
    
    def _append_output(self, text: str):
        """Append text to console output"""
        self.console_output.insertPlainText(text)
        scrollbar = self.console_output.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def _update_progress(self, value: int):
        """Update progress bar"""
        self.progress_bar.setValue(value)
    
    def _on_build_finished(self, success: bool, message: str):
        """Handle build completion"""
        self.console_output.append("\n" + "=" * 70)
        self.console_output.append(message)
        self.console_output.append("=" * 70)
        
        # Re-enable UI
        self.start_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.back_button.setEnabled(True)
        
        if success:
            self.progress_bar.setValue(100)
            self.open_folder_button.setVisible(True)
            QMessageBox.information(self, "Success", message)
        else:
            QMessageBox.critical(self, "Build Failed", message)
    
    def _open_project_folder(self):
        """Open the project folder in file explorer"""
        project_path = os.path.join(self.selected_path, self.project_name)
        
        system = platform.system()
        try:
            if system == "Windows":
                os.startfile(project_path)
            elif system == "Darwin":
                subprocess.run(["open", project_path])
            else:
                subprocess.run(["xdg-open", project_path])
        except Exception as e:
            QMessageBox.warning(self, "Error", 
                              f"Could not open folder:\n{str(e)}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    dark_palette = QPalette()
    dark_palette.setColor(QPalette.Window, QColor(30, 30, 30))
    dark_palette.setColor(QPalette.WindowText, QColor(224, 224, 224))
    dark_palette.setColor(QPalette.Base, QColor(45, 45, 48))
    dark_palette.setColor(QPalette.AlternateBase, QColor(30, 30, 30))
    dark_palette.setColor(QPalette.ToolTipBase, QColor(224, 224, 224))
    dark_palette.setColor(QPalette.ToolTipText, QColor(224, 224, 224))
    dark_palette.setColor(QPalette.Text, QColor(224, 224, 224))
    dark_palette.setColor(QPalette.Button, QColor(45, 45, 48))
    dark_palette.setColor(QPalette.ButtonText, QColor(224, 224, 224))
    dark_palette.setColor(QPalette.BrightText, QColor(255, 0, 0))
    dark_palette.setColor(QPalette.Link, QColor(0, 212, 255))
    dark_palette.setColor(QPalette.Highlight, QColor(0, 212, 255))
    dark_palette.setColor(QPalette.HighlightedText, QColor(30, 30, 30))
    app.setPalette(dark_palette)
    
    window = WizardWindow()
    window.show()
    sys.exit(app.exec_())