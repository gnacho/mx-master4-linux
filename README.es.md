# MX Master 4 en Linux

![MX Master 4](assets/mx-master-4.png)

Configuración completa del **Logitech MX Master 4** en Linux (GNOME/Wayland,
distros Arch) sacando el máximo partido al hardware sin la app propietaria
Logi Options+.

| Función | Cómo se consigue aquí |
|---|---|
| Carraca de la rueda | La gestiona **Solaar**: `scroll-ratchet = Carraca`, `smart-shift = 50` (carraca estricta) |
| Botón de gesto (pulgar grande, `0xc3`) | **Captura de pantalla** (`KEY_PRINT`) vía logiops |
| Botón Smart Shift (tras la rueda, `0xc4`) | Lo gestiona **Solaar** (rueda/DPI) — logid lo mapea a `None` |
| Botón háptico (`0x1a0`) | **Fly-Pie**: F13 → `Ctrl+Space` mantenido abre/cierra el menú radial |
| Vibración háptica | `mx-haptic.py` reproduce waveforms con la librería oficial |

> El MX Master 4 (WPID **B042**) expone las features **SMART SHIFT ENHANCED**
> (`0x2111`) y **HIRES WHEEL** (`0x2121`). Este repo documenta cómo controlar la
> carraca electromagnética de forma fiable — incluido el truco de HID++ que costó
> una tarde entera (ver abajo).

## Por qué esta configuración

En Linux no hay Logi Options+ oficial, así que el MX4 lo gestionan tres piezas
que **no deben pelearse** entre sí:

1. **Solaar** — GUI/CLI dueño de la rueda, el DPI y la carraca. Habla HID++ con
   el ratón a través del receiver Logi Bolt.
2. **logiops** (`logid`) — remapea botones a teclas (captura, háptico → F13).
3. **`mx-haptic-btn.py`** — daemon de usuario que captura el input virtual de
   logid y convierte F13 en `Ctrl+Space` mantenido para Fly-Pie, reinyectando
   el resto por un dispositivo uinput.

### Mapa de botones (no reasignar sin pensarlo)

| CID | Botón físico | Acción | Quién lo gestiona |
|---|---|---|---|
| `0xc3` | Gesture (pulgar grande) | Captura de pantalla (`KEY_PRINT`) | logid |
| `0xc4` | Smart Shift (tras la rueda) | Carraca / DPI | Solaar |
| `0x1a0` | Haptic | Fly-Pie (F13 → Ctrl+Space) | `mx-haptic-btn.py` |

## Ficheros

- `install.sh` — instalador completo (logiops-git + Solaar, udev/uinput, logid, daemon, carraca).
- `logid.cfg` — config de logiops → `/etc/logid.cfg`. **Sin** bloques
  `smartshift {}` / `hiresscroll {}` a propósito (los gestiona Solaar; ponerlos = contienda).
- `mx-haptic-btn.py` — daemon de usuario: EVIOCGRAB del input virtual de logid,
  F13 → Ctrl+Space mantenido para Fly-Pie, reinyecta el resto vía uinput.
- `mx-haptic-btn.service` — unit de usuario (usa `%h`, `Restart=always`).
- `mx-haptic.py` — reproduce waveforms hápticos con la librería de Solaar
  (sin hidraw hardcodeado: encuentra el MX4 automáticamente).

## Instalación

```bash
git clone https://github.com/gnacho/mx-master4-linux
cd mx-master4-linux
bash install.sh        # requiere helper AUR (paru/yay)
```

Instala `logiops-git`, `solaar`, las reglas udev/uinput, `logid`, el daemon de
usuario y fuerza la carraca en el ratón. Ejecútalo tú — pide sudo para los
pasos de root.

También necesitas la extensión GNOME **Fly-Pie** (atajo Ctrl+Space).

## Cómo funciona la carraca (la parte importante)

El modo de la rueda vive en la feature **SMART SHIFT ENHANCED** (`0x2111`),
registro de 4 bytes:

```
[mode, threshold, torque, reserved]
  mode: 1 = Freespin (giro libre), 2 = Ratcheted (carraca)
```

- `scroll-ratchet = Carraca` + `smart-shift` alto = carraca estricta.
- El modo es **volátil**: se pierde al dormir el ratón. Solaar solo lo re-aplica
  al reconectar, no de forma periódica. Si la rueda vuelve al giro libre:

```bash
solaar config "MX Master 4" scroll-ratchet Carraca
solaar config "MX Master 4" smart-shift 50
```

### ⚠️ Truco de HID++: feature ID, no índice

Al hablar HID++ 2.0 con la librería de Solaar, `feature_request` espera el
**SupportedFeature** NamedInt (`0x2111`), **no** el índice de la feature.

```python
from logitech_receiver import base, receiver
from logitech_receiver.hidpp20_constants import SupportedFeature as C

def find_mx4():
    for info in base.receivers():
        r = receiver.create_receiver(base, info)
        if not r:
            continue
        for d in r:
            if d.online and "MX Master 4" in str(d.name):
                return d
    return None

d = find_mx4()

# ❌ INCORRECTO — esto es el ÍNDICE, no el feature ID
idx = d.features[C.SMART_SHIFT_ENHANCED]   # → 17
d.feature_request(idx, 0x20, ...)           # → FeatureCallError error=5

# ✅ CORRECTO — pasar el SupportedFeature
d.feature_request(C.SMART_SHIFT_ENHANCED, 0x10)                        # leer
d.feature_request(C.SMART_SHIFT_ENHANCED, 0x20, 0x02, 0xc8, 0x4b, 0x00)  # escribir
# mode=2 (Carraca), threshold=200, torque=75 → el estado que funciona
```

**Síntoma de este error**: Solaar reporta `scroll-ratchet = Carraca` y el
registro parece correcto, pero la rueda físicamente va en giro libre y ningún
write manual surte efecto. Costó una tarde entera de "¿será hardware?" (no lo era).

### Feature HIRES WHEEL (`0x2121`) — el interruptor físico de carraca

- `0x00` caps, `0x10` mode, `0x30` leer ratchet, `0x40` escribir ratchet.
- `ratchet byte & 0x01` = 1 → **Normal wheel mode (carraca)**, 0 → giro libre.
- Solaar solo lee el ratchet; nunca lo escribe.

## Problemas potenciales

### La rueda va en giro libre y no engancha la carraca

1. `solaar config "MX Master 4" scroll-ratchet` — si dice Carraca pero la rueda
   va libre, el registro está desincronizado. Re-aplicar el comando de arriba.
2. Comprobar que `logid` corre (`systemctl is-active logid`) y el daemon
   (`systemctl --user is-active mx-haptic-btn`).
3. Si se abrió la GUI de Solaar, puede haber reseteado `hires-smooth-resolution` —
   reiniciar logid y re-aplicar la carraca.
4. **Caso real (5-Ago-2026)**: parecía hardware/batería, pero el modo carraca se
   había perdido al dormir el ratón y nadie lo re-aplicaba. El fix fue escribir
   el registro `0x2111` con `mode=2` usando el feature correcto.

### Los botones de captura o Fly-Pie no responden

- `logid` activo y con los tres CIDs (`systemctl status logid`).
- Daemon activo capturando `event20` (LogiOps Virtual Input):
  `journalctl --user -u mx-haptic-btn -b`.
- Si el daemon muere con `OSError [Errno 19] No such device` se reinicia solo
  (`Restart=always`); si persiste, revisar que logid crea el input virtual.

### La carraca se pierde al dormir el ratón (modo volátil)

- Re-aplicar: `solaar config "MX Master 4" scroll-ratchet Carraca`.
- Si ocurre a menudo, añadir un timer systemd de usuario que lo re-aplique cada X min.

### Helper de vibración háptica

```bash
mx-haptic.py wave      # todos los waveforms: sharp_change, damp_change, knock, wave…
mx-haptic.py knock 60
```

Usa la librería de Solaar para encontrar el MX4 — sin rutas `/dev/hidraw` hardcodeadas.

## Referencias

- **Página del producto Logitech MX Master 4**: <https://www.logitech.com/en-us/shop/p/mx-master-4>
- **Solaar** (gestor de dispositivos Logitech, GPL-2.0): <https://github.com/pwr-Solaar/Solaar>
- **logiops** (config Linux para dispositivos Logitech HID++, MIT):
  <https://github.com/PixlOne/logiops>
- **Fly-Pie** (extensión GNOME de menú radial, GPL-3.0):
  <https://github.com/Schneegans/Fly-Pie>

## Agradecimientos

- **[Solaar](https://github.com/pwr-Solaar/Solaar)**: esta config no existiría
  sin él — la rueda, la carraca y el háptico pasan por su librería. Gracias a
  los mantenedores y colaboradores de Solaar.
- **[logiops](https://github.com/PixlOne/logiops)**: remapeo limpio de botones
  que por fin hace útil el botón de gesto en Linux.
- **[Fly-Pie](https://github.com/Schneegans/Fly-Pie)**: el menú radial que
  convierte el botón háptico en algo realmente útil.
- **Logitech** por fabricar un ratón que sigue siendo el mejor en Linux incluso
  sin software oficial.

## Licencia

[AGPL-3.0](LICENSE). Logitech, Logi y todas las marcas de Logitech son propiedad
de Logitech Europe S.A. y/o sus filiales. Este proyecto no está afiliado ni
respaldado por Logitech.
