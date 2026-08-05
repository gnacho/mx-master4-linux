# MX Master 4 — Configuración Linux (Solaar + logiops + daemon Fly-Pie)

Configuración completa del **Logitech MX Master 4** en Linux (CachyOS/Arch, GNOME/Wayland)
tras el rediseño del 5-Ago-2026. **Repo local** — no preparado para publicar
(rutas de usuario hardcodeadas, sin auto-detección de hidraw).

## Resumen de la arquitectura

```
┌────────────────────────────────────────────────────────────────────┐
│  Ratón MX4 (firmware)                                              │
│   • Carraca/DPI: feature SMART_SHIFT_ENHANCED (0x2111)            │
│   • Botones: 0xc3 (gesto pulgar), 0xc4 (SmartShift), 0x1a0 (háp.) │
└───────────────────────────────┬────────────────────────────────────┘
                                │ Logi Bolt receiver (/dev/hidraw3)
        ┌───────────────────────┴────────────────────────┐
        ▼                                                 ▼
   SOLAAR (dueño rueda/DPI)                     LOGID / logiops (dueño botones)
   • scroll-ratchet = Carraca                   • 0xc3 → KEY_PRINT (captura)
   • smart-shift = 50 (estricta)                • 0xc4 → None (lo gestiona Solaar)
   • hires-smooth-resolution = false            • 0x1a0 → KEY_F13 (háptico)
        │                                        │
        │                                        ▼
        │                             VIRTUAL INPUT "LogiOps Virtual Input"
        │                                        │
        │                                        ▼
        │                             DAEMON mx-haptic-btn.py (EVIOCGRAB)
        │                                        │
        │                                        ├─ F13 press → Ctrl+Space HOLD → Fly-Pie abre
        │                                        ├─ F13 release → Ctrl+Space suelta → Fly-Pie cierra
        │                                        └─ resto (KEY_PRINT, scroll…) → reinyecta vía uinput
```

## Mapeo de botones (NO CAMBIAR sin pensarlo)

| Cid | Botón físico | Acción | Quién lo gestiona |
|---|---|---|---|
| `0xc3` | Gesture (pulgar GRANDE) | **Captura de pantalla** (KEY_PRINT) | logid |
| `0xc4` | Smart Shift (superior tras rueda) | Carraca/DPI | **Solaar** (logid lo tiene a None) |
| `0x1a0` | Haptic | **Fly-Pie** (F13 → Ctrl+Space) | daemon mx-haptic-btn |

> `0xc3` fue lo PRIMERO que pidió el usuario — no reasignarlo a nada más.
> `0xc4`: en logid es `type: "None"` a propósito; Solaar lo gestiona. No mapearlo
> en logid (contienda → carraca inconsistente).

## Ficheros

- `install.sh` — instalador completo (AUR logiops-git + Solaar, udev/uinput, logid, daemon, carraca).
- `logid.cfg` — config de logiops → `/etc/logid.cfg`. **NO** lleva bloques
  `smartshift {}` ni `hiresscroll {}` (los gestiona Solaar; ponerlos = contienda).
- `mx-haptic-btn.py` — daemon de usuario: EVIOCGRAB del virtual input de logid,
  F13→Ctrl+Space para Fly-Pie, reinyecta el resto. No toca HID++.
- `mx-haptic-btn.service` — unit de usuario (apunta a `~/.local/bin/`, Restart=always).
- `mx-haptic.py` — helper de vibración háptica (HID++ raw). Uso: `mx-haptic.py <waveform>`.

## Carraca (modo ratchet) — cómo funciona

- El modo vive en la feature **SMART_SHIFT_ENHANCED (0x2111)**, registro de 4 bytes:
  `[mode, threshold, torque, reserved]`.
  - `mode`: **1 = Freespin (giro libre)**, **2 = Ratcheted (carraca)**.
  - Umbral alto + `scroll-ratchet=Carraca` en Solaar = carraca estricta.
- **Es VOLÁTIL**: se pierde al dormir el ratón. Solaar solo lo re-aplica al reconectar,
  NO de forma periódica. Si vuelve a caer a giro libre: re-aplicar
  `solaar config "MX Master 4" scroll-ratchet Carraca`.

### Comandos útiles

```bash
# Leer el estado físico real de la rueda (vía Solaar, mejor que solaar show)
solaar config "MX Master 4" scroll-ratchet
solaar config "MX Master 4" smart-shift

# Forzar carraca estricta
solaar config "MX Master 4" scroll-ratchet Carraca
solaar config "MX Master 4" smart-shift 50
```

### ⚠️ LECCIÓN CRÍTICA HID++ (5-Ago-2026) — feature ID, NO índice

Para leer/escribir features por HID++ con la librería de Solaar:

```python
# ❌ INCORRECTO: idx es el ÍNDICE de la feature (17), NO lo que espera feature_request
idx = d.features[C.SMART_SHIFT_ENHANCED]      # → 17
d.feature_request(idx, 0x20, ...)              # → FeatureCallError error=5 (invalid argument)

# ✅ CORRECTO: pasar el SupportedFeature (0x2111)
d.feature_request(C.SMART_SHIFT_ENHANCED, 0x10)                       # leer
d.feature_request(C.SMART_SHIFT_ENHANCED, 0x20, 0x02, 0xc8, 0x4b, 0x00)  # escribir
# mode=2 (carraca), threshold=200, torque=75 → el estado que funcionaba
```

`device.feature_request(feature, fn, *params)` espera el **NamedInt** de
`hidpp20_constants.SupportedFeature` (p.ej. `C.SMART_SHIFT_ENHANCED` = 0x2111),
**nunca** el índice devuelto por `d.features[...]`. El índice solo sirve para
`d.features.get_feature(idx)` al inspeccionar la lista de features.

**Síntoma de este error**: Solaar dice `scroll-ratchet = Carraca` y el registro leído
parece correcto, pero la rueda va en giro libre y ningún write manual surte efecto.

### Feature HIRES WHEEL (0x2121) — interruptor físico

- `0x00` caps, `0x10` mode, `0x30` ratchet (leer), `0x40` ratchet (escribir).
- `ratchet byte & 0x01` = 1 → **Normal wheel mode (carraca)**, 0 → free wheel.
- Solaar solo LEE el ratchet, no lo escribe.

## Troubleshooting

### La rueda va en giro libre y no hay carraca

1. `solaar config "MX Master 4" scroll-ratchet` → si dice Carraca pero va libre,
   el registro puede estar desincronizado. Re-aplicar (comando de arriba).
2. Comprobar que logid está corriendo (`systemctl is-active logid`) y el daemon
   (`systemctl --user is-active mx-haptic-btn`).
3. Si Solaar GUI estuvo abierta: puede haber pisado `hires-smooth-resolution` →
   reiniciar logid y re-aplicar carraca.
4. **Caso real (5-Ago-2026)**: parecía hardware/batería, pero era que el modo carraca
   se había perdido al dormir el ratón y nadie lo re-aplicaba. El fix fue escribir
   el registro 0x2111 con `mode=2` usando el feature correcto.

### El botón de captura o Fly-Pie no responden

- `logid` activo y con los 3 cids (`systemctl status logid`).
- Daemon activo y haciendo EVIOCGRAB de `event20` (LogiOps Virtual Input):
  `journalctl --user -u mx-haptic-btn -b`.
- Si el daemon cae con `OSError [Errno 19] No such device` → se reinicia solo
  (Restart=always); si persiste, revisar que logid crea el virtual input.

### La carraca se pierde al dormir el ratón (modo volátil)

- Re-aplicar: `solaar config "MX Master 4" scroll-ratchet Carraca`.
- Si molesta a menudo, montar timer systemd de usuario que lo re-aplique cada X min.

## Instalación (tras reinstalar)

```bash
cd Proyectos/repos/mx-master4-git
bash install.sh
```

Requiere paru/yay. Instala: logiops-git (AUR), Solaar, uinput/udev, logid,
daemon de usuario y fuerza la carraca. Ejecutarlo tú (pide sudo).
