"""Settings dialog for model/device/hotkey options."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
)

from spokentext.audio import list_input_devices
from spokentext.config import (
    HOTKEY_CHOICES,
    MODEL_CHOICES,
    SILENCE_ENDPOINT_ACTION_CHOICES,
    AppConfig,
)


class SettingsDialog(QDialog):
    """Small settings window matching requested controls."""

    def __init__(self, config: AppConfig, parent: object | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("SpokenText Settings")
        self.setMinimumWidth(420)
        self._config = config

        self.model_combo = QComboBox()
        self.model_combo.addItems(MODEL_CHOICES)
        self.model_combo.setCurrentText(config.model_size)

        self.device_combo = QComboBox()
        self.device_combo.addItems(list_input_devices())
        index = self.device_combo.findText(config.audio_device_name)
        self.device_combo.setCurrentIndex(max(index, 0))

        self.hotkey_combo = QComboBox()
        for code, label in HOTKEY_CHOICES.items():
            self.hotkey_combo.addItem(label, code)
        hotkey_index = self.hotkey_combo.findData(config.hotkey_mode)
        self.hotkey_combo.setCurrentIndex(max(hotkey_index, 0))

        self.copy_checkbox = QCheckBox("Always copy final transcript to clipboard")
        self.copy_checkbox.setChecked(config.always_copy_to_clipboard)

        self.low_vram_checkbox = QCheckBox("Low vRAM mode")
        self.low_vram_checkbox.setChecked(config.low_vram_mode)

        self.silence_timeout_spin = QDoubleSpinBox()
        self.silence_timeout_spin.setRange(0.3, 5.0)
        self.silence_timeout_spin.setSingleStep(0.1)
        self.silence_timeout_spin.setDecimals(1)
        self.silence_timeout_spin.setSuffix(" seconds")
        self.silence_timeout_spin.setValue(float(config.silence_timeout_seconds))

        self.endpoint_action_combo = QComboBox()
        for code, label in SILENCE_ENDPOINT_ACTION_CHOICES.items():
            self.endpoint_action_combo.addItem(label, code)
        endpoint_action_index = self.endpoint_action_combo.findData(config.silence_endpoint_action)
        self.endpoint_action_combo.setCurrentIndex(max(endpoint_action_index, 0))

        form = QFormLayout()
        form.addRow("Model size", self.model_combo)
        form.addRow("Audio input device", self.device_combo)
        form.addRow("Global hotkey", self.hotkey_combo)
        form.addRow("Silence Timeout", self.silence_timeout_spin)
        form.addRow("Silence endpoint action", self.endpoint_action_combo)
        form.addRow("", self.low_vram_checkbox)
        form.addRow("", self.copy_checkbox)

        buttons = QHBoxLayout()
        save_button = QPushButton("Save")
        cancel_button = QPushButton("Cancel")
        save_button.clicked.connect(self.accept)
        cancel_button.clicked.connect(self.reject)
        buttons.addStretch(1)
        buttons.addWidget(cancel_button)
        buttons.addWidget(save_button)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addLayout(buttons)
        self.setLayout(layout)

    def updated_config(self) -> AppConfig:
        """Return config copy based on current field values."""
        return replace(
            self._config,
            model_size=self.model_combo.currentText(),
            audio_device_name=self.device_combo.currentText(),
            hotkey_mode=str(self.hotkey_combo.currentData()),
            always_copy_to_clipboard=self.copy_checkbox.isChecked(),
            silence_timeout_seconds=float(self.silence_timeout_spin.value()),
            silence_endpoint_action=str(self.endpoint_action_combo.currentData()),
            low_vram_mode=self.low_vram_checkbox.isChecked(),
        )

