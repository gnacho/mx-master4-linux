#!/bin/bash
# ============================================================
#  MX Master 4 - Instalador completo (CachyOS / Arch)
#  Restaura todas las funcionalidades del ratón tras reinstalar.
#
#  Mapeos (logid + daemon):
#   - Gesture button (0xc3, pulgar grande) -> Captura de pantalla (KEY_PRINT)
#   - Smart Shift   (0xc4, botón superior) -> gestionado por Solaar (carraca/DPI)
#   - Botón háptico (0x1a0)                -> KEY_F13; daemon lo convierte en
#                                            Ctrl+Space mantenido -> Fly-Pie
#
#  Rueda/carraca: la gestiona SOLAAR (scroll-ratchet=Carraca, smart-shift alto).
#  NO se configuran smartshift/hiresscroll en logid.cfg (contienda con Solaar).
#
#  Requisitos: AUR helper (paru o yay), extensión GNOME Fly-Pie instalada,
#              Solaar instalado.
#  Uso:  bash install.sh   (pide sudo para los pasos de root; ejecútalo TÚ)
# ============================================================
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"

echo "==> [1/7] Instalando logiops-git (AUR), Solaar y dependencias..."
if ! command -v paru >/dev/null 2>&1 && ! command -v yay >/dev/null 2>&1; then
  echo "ERROR: necesitas 'paru' o 'yay' (AUR helper). Instálalo primero." >&2
  exit 1
fi
AUR=$(command -v paru || command -v yay)
sudo pacman -S --needed --noconfirm cmake cppdap jsoncpp libconfig libevdev systemd-libs glib2 rhash solaar
$AUR -S --needed --noconfirm logiops-git

echo "==> [2/7] Config logid -> /etc/logid.cfg"
sudo install -m644 "$HERE/logid.cfg" /etc/logid.cfg

echo "==> [3/7] uinput: autoload + regla udev (acceso grupo input)"
echo "uinput" | sudo tee /etc/modules-load.d/uinput.conf >/dev/null
sudo modprobe uinput || true
cat <<'RULE' | sudo tee /etc/udev/rules.d/80-uinput.rules >/dev/null
ACTION=="add", SUBSYSTEM=="misc", KERNEL=="uinput", MODE="0660", GROUP="input"
RULE
sudo udevadm control --reload-rules
sudo usermod -aG input "$USER" || true

echo "==> [4/7] Habilitando logid"
sudo systemctl enable --now logid

echo "==> [5/7] Helpers y daemon (usuario) en ~/.local/bin"
mkdir -p "$HOME/.local/bin"
install -m755 "$HERE/mx-haptic.py"      "$HOME/.local/bin/"
install -m755 "$HERE/mx-haptic-btn.py"  "$HOME/.local/bin/"
mkdir -p "$HOME/.config/systemd/user"
install -m644 "$HERE/mx-haptic-btn.service" "$HOME/.config/systemd/user/"

echo "==> [6/7] Activando daemon de usuario"
systemctl --user daemon-reload
systemctl --user enable --now mx-haptic-btn.service

echo "==> [7/7] Solaar: forzar carraca estricta en el ratón"
sleep 3
solaar config "MX Master 4" scroll-ratchet Carraca || true
solaar config "MX Master 4" scroll-ratchet-torque 20 || true
solaar config "MX Master 4" smart-shift 50 || true

echo
echo "============================================================"
echo "  ✓ MX Master 4 configurado."
echo "    - logid (sistema):      systemctl status logid"
echo "    - daemon botones:       systemctl --user status mx-haptic-btn"
echo "    - helper vibración:     ~/.local/bin/mx-haptic.py <waveform>"
echo "    - carraca (Solaar):     solaar config 'MX Master 4' scroll-ratchet"
echo "  Notas:"
echo "    - Fly-Pie: atajo Ctrl+Space, botón háptico lo abre (press/release)."
echo "    - Solaar GUI: NO tocar mapeos de Gesture/SmartShift/Haptic (logid los desvía)."
echo "    - Si la carraca cae a giro libre al dormir el ratón, re-aplicar:"
echo "      solaar config 'MX Master 4' scroll-ratchet Carraca"
echo "  Reinicia si cambiaste de kernel (uinput debe cargar)."
echo "============================================================"
