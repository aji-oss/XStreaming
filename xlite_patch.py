# Patch xCloud Lite: dijalankan saat build, berhenti kalau kode sumber sudah berubah.
import re


def patch(path, pairs):
    s = open(path, encoding='utf-8').read()
    for old, new, count in pairs:
        found = s.count(old)
        if found != count:
            raise SystemExit(f'PATCH GAGAL {path}: {old!r} ketemu {found}, harusnya {count}')
        s = s.replace(old, new)
    open(path, 'w', encoding='utf-8').write(s)


def hide_free_right_stick(path):
    s = open(path, encoding='utf-8').read()
    s, n = re.subn(r'(right: 0,\s+top: 0,\s+zIndex: 9,)', r'\1\n opacity: 0,', s)
    if n != 1:
        raise SystemExit(f'PATCH GAGAL {path}: analog kanan ketemu {n}')
    open(path, 'w', encoding='utf-8').write(s)


C = 'src/components/'

# 1. Analog kanan mode bebas jadi tak terlihat
hide_free_right_stick(C + 'CustomVirtualGamepad.tsx')
hide_free_right_stick(C + 'VirtualGamepad.tsx')

# 2. Tombol gandaan punya id sendiri
patch(C + 'CustomVirtualGamepad.tsx', [
    ('key={button.name}', 'key={button.id ?? button.name}', 6),
])

E = C + 'VirtualGamepadEditor.tsx'
patch(E, [
    ('  name: string;\n  x: number;', '  id?: string;\n  name: string;\n  x: number;', 1),
    ('if (button.name === name) {', 'if ((button.id ?? button.name) === name) {', 1),
    ('button.name === currentButton ?', '(button.id ?? button.name) === currentButton ?', 2),
    ('setCurrentButton(button.name);', 'setCurrentButton(button.id ?? button.name);', 2),
    ('handleDrag(button.name,', 'handleDrag(button.id ?? button.name,', 2),
    ('key={button.name + reloadKey}', "key={(button.id ?? button.name) + reloadKey}", 2),
    ('  const handleReset = () => {', '''  const selected = buttons.find(b => (b.id ?? b.name) === currentButton);

  const handleDuplicate = () => {
    if (!selected) {
      return;
    }
    const copy = {
      ...selected,
      id: `${selected.name}#${Date.now()}`,
      x: selected.x + 60,
      y: selected.y + 20,
      show: true,
    };
    setButtons([...buttons, copy]);
    setShowButtonModal(false);
    setReloadKey(Date.now());
  };

  const handleRemove = () => {
    setButtons(buttons.filter(b => (b.id ?? b.name) !== currentButton));
    setShowButtonModal(false);
  };

  const handleReset = () => {''', 1),
    ('''              </RadioButton.Group>
''', '''              </RadioButton.Group>
              {selected && !selected.name.endsWith('Stick') && (
                <Button mode="contained" onPress={handleDuplicate}>
                  Gandakan tombol
                </Button>
              )}
              {selected?.id && (
                <Button mode="text" onPress={handleRemove}>
                  Hapus gandaan
                </Button>
              )}
''', 1),
    # tombol tersembunyi tetap tampak samar di editor supaya bisa dimunculkan lagi
    ('''        if (!button.show) {
          return null;
        }
        return (
          <Draggable''', '''        return (
          <Draggable''', 1),
    ('''            <GamepadButton
              name={button.name}
              width={button.width ?? 50}
              height={button.height ?? 50}
              scale={button.scale ?? 1}
            />''', '''            <View style={{opacity: button.show === false ? 0.3 : 1}}>
              <GamepadButton
                name={button.name}
                width={button.width ?? 50}
                height={button.height ?? 50}
                scale={button.scale ?? 1}
              />
            </View>''', 1),
    ('setCurrentShow(button.show ?? true);', 'setCurrentShow(button.show !== false);', 2),
])

patch('src/pages/CustomGamepad.tsx', [
    ('b.name === name', '(b.id ?? b.name) === name', 1),
    ('b.name === currentButton', '(b.id ?? b.name) === currentButton', 2),
    ('setCurrentButton(button.name);', 'setCurrentButton(button.id ?? button.name);', 2),
    ('handleDrag(button.name,', 'handleDrag(button.id ?? button.name,', 2),
    ('key={button.name + reloader}', 'key={(button.id ?? button.name) + reloader}', 2),
])

# 3. Ikon pindah ke sentuhan native di dalam game
patch('src/pages/NativeStream.tsx', [
    ('  const [showVirtualGamepad, setShowVirtualGamepad] = React.useState(false);\n',
     '''  const [showVirtualGamepad, setShowVirtualGamepad] = React.useState(false);
  const [touchMode, setTouchMode] = React.useState(
    () => !!getSettings().native_touch,
  );
''', 1),
    ('Platform.isTV ? 0 : _settings.native_touch ? 10 : 0,', 'Platform.isTV ? 0 : 10,', 1),
    ('if (!webrtcClient || !settings.native_touch) {', 'if (!webrtcClient || !touchMode) {', 1),
    ('[settings.native_touch, webrtcClient],', '[touchMode, webrtcClient],', 1),
    ("const video_format = settings.native_touch ? '' : settings.video_format;",
     "const video_format = touchMode ? '' : settings.video_format;", 1),
    ('enabled={!!settings.native_touch && !isInPictureInPicture}',
     'enabled={touchMode && !isInPictureInPicture}', 3),
    ('if (isInPictureInPicture || !showVirtualGamepad) {',
     'if (isInPictureInPicture || !showVirtualGamepad || touchMode) {', 1),
    ('      {renderVirtualGamepad()}\n', '''      {renderVirtualGamepad()}

      {!Platform.isTV && !loading && !isInPictureInPicture && (
        <View
          style={{position: 'absolute', top: 0, left: '50%', marginLeft: -24, zIndex: 20}}>
          <IconButton
            icon={touchMode ? 'gamepad-variant' : 'gesture-tap'}
            iconColor="#fff"
            size={24}
            style={{opacity: 0.45}}
            onPress={() => setTouchMode(value => !value)}
          />
        </View>
      )}
''', 1),
])
# ===== Tahap 2: combo, sembunyi/hapus, analog per sisi, geser kamera, gambar =====
import glob

XLITE = r"""import React from 'react';
import {View, Text, StyleSheet, ScrollView, TouchableOpacity} from 'react-native';
import Slider from '@react-native-community/slider';

const short: any = {LeftTrigger: 'LT', RightTrigger: 'RT', LeftShoulder: 'LB',
  RightShoulder: 'RB', LeftThumb: 'L3', RightThumb: 'R3', DPadUp: '↑',
  DPadDown: '↓', DPadLeft: '←', DPadRight: '→'};

export const ComboFace = ({button}: any) => {
  const size = 60 * (button.scale ?? 1);
  return (
    <View style={[styles.face, {width: size, height: size, borderRadius: size / 2}]}>
      <Text style={styles.label}>
        {button.combo.map((n: string) => short[n] ?? n).join(button.sequence ? '›' : '+')}
      </Text>
    </View>
  );
};

export const ComboButton = ({button, opacity, onPressIn, onPressOut}: any) => {
  const run = React.useRef<any>({timers: [], pressed: [], held: false});
  const release = () => {
    run.current.pressed.forEach((n: string) => onPressOut(n));
    run.current.pressed = [];
  };
  const press = (n: string) => {
    run.current.pressed.push(n);
    onPressIn(n);
  };
  const start = () => {
    const r = run.current;
    r.timers.forEach(clearTimeout);
    release();
    r.held = true;
    r.timers = [];
    button.combo.forEach((n: string, i: number) => {
      if (!button.sequence || i === 0) {
        press(n);
        return;
      }
      r.timers.push(setTimeout(() => {
        press(n);
        if (i === button.combo.length - 1 && !r.held) {
          r.timers.push(setTimeout(release, 90));
        }
      }, i * 100));
    });
  };
  const end = () => {
    const r = run.current;
    r.held = false;
    if (!button.sequence || r.pressed.length === button.combo.length) {
      release();
    }
  };
  React.useEffect(() => () => {
    run.current.timers.forEach(clearTimeout);
    release();
  }, []);
  return (
    <View onTouchStart={start} onTouchEnd={end} onTouchCancel={end}
      style={{position: 'absolute', zIndex: 10, left: button.x, top: button.y, opacity}}>
      <ComboFace button={button} />
    </View>
  );
};

export const LookZone = ({sens, onMove}: any) => {
  const last = React.useRef<any>(null);
  const timer = React.useRef<any>(null);
  const stop = () => onMove('right', {x: 0, y: 0});
  React.useEffect(() => () => {
    clearTimeout(timer.current);
    stop();
  }, []);
  const find = (e: any) =>
    e.nativeEvent.changedTouches.find((t: any) => t.identifier === last.current?.id);
  const end = (e: any) => {
    if (find(e)) {
      last.current = null;
      clearTimeout(timer.current);
      stop();
    }
  };
  return (
    <View
      style={StyleSheet.absoluteFill}
      onTouchStart={e => {
        const t: any = e.nativeEvent;
        if (!last.current) {
          last.current = {id: t.identifier, x: t.pageX, y: t.pageY};
        }
      }}
      onTouchMove={e => {
        const t: any = find(e);
        if (!t) {
          return;
        }
        const dx = t.pageX - last.current.x;
        const dy = t.pageY - last.current.y;
        const d = Math.hypot(dx, dy);
        if (d < 0.3) {
          return;
        }
        last.current = {id: t.identifier, x: t.pageX, y: t.pageY};
        const power = Math.min(1, 0.2 + d * sens * 0.04);
        onMove('right', {x: (dx / d) * power, y: (dy / d) * power});
        clearTimeout(timer.current);
        timer.current = setTimeout(stop, 60);
      }}
      onTouchEnd={end}
      onTouchCancel={end}
    />
  );
};

const rows = [
  ['xl_sharp', 'Ketajaman', 0, 100, 0],
  ['xl_bright', 'Brightness', -30, 30, 0],
  ['xl_contrast', 'Kontras', 50, 150, 100],
  ['xl_sat', 'Saturasi', 0, 200, 100],
  ['xl_sens', 'Sensitivitas kamera', 1, 6, 2],
] as const;

export const XLitePanel = ({settings, onChange, onClose}: any) => (
  <View style={styles.panel}>
    <ScrollView>
      {rows.map(([key, title, min, max, def]) => (
        <View key={key}>
          <Text style={styles.label}>{title}: {settings[key] ?? def}</Text>
          <Slider minimumValue={min} maximumValue={max} step={1}
            value={settings[key] ?? def}
            onSlidingComplete={(v: number) => onChange({[key]: v})} />
        </View>
      ))}
      <TouchableOpacity style={styles.btn}
        onPress={() => onChange({xl_look: settings.xl_look === false})}>
        <Text style={styles.label}>
          Geser layar = kamera: {settings.xl_look === false ? 'MATI' : 'NYALA'}
        </Text>
      </TouchableOpacity>
      <TouchableOpacity style={styles.btn}
        onPress={() => {
          const next: any = {};
          rows.forEach(r => (next[r[0]] = r[4]));
          onChange(next);
          onClose();
        }}>
        <Text style={styles.label}>Reset</Text>
      </TouchableOpacity>
      <TouchableOpacity style={styles.btn} onPress={onClose}>
        <Text style={styles.label}>Tutup</Text>
      </TouchableOpacity>
    </ScrollView>
  </View>
);

const styles = StyleSheet.create({
  face: {backgroundColor: 'rgba(60,60,60,0.8)', borderWidth: 2, borderColor: '#fff',
    alignItems: 'center', justifyContent: 'center'},
  label: {color: '#fff', fontSize: 13, textAlign: 'center'},
  panel: {position: 'absolute', top: 40, bottom: 20, right: 20, width: 260,
    padding: 10, borderRadius: 10, backgroundColor: 'rgba(0,0,0,0.75)', zIndex: 30},
  btn: {padding: 10},
});
"""
open('src/components/XLite.tsx', 'w', encoding='utf-8').write(XLITE)


def sub(path, pattern, repl, count=1):
    s = open(path, encoding='utf-8').read()
    s, n = re.subn(pattern, lambda m: repl(m) if callable(repl) else repl, s)
    if n != count:
        raise SystemExit(f'PATCH GAGAL {path}: {pattern!r} ketemu {n}, harusnya {count}')
    open(path, 'w', encoding='utf-8').write(s)


G = C + 'CustomVirtualGamepad.tsx'
sub(G, r"(import GamepadButton from[^\n]*\n)", lambda m: m[1] + "import {ComboButton} from './XLite';\n")
sub(G, r"  refreshKey\?: number;\n", "  refreshKey?: number;\n  lookOn?: boolean;\n")
sub(G, r"  refreshKey = 0,\n", "  refreshKey = 0,\n  lookOn = false,\n")
sub(G, r"\{opacity\},", "{opacity: o},", 4)
patch(G, [('if (localSettings.virtual_gamepad_joystick === 1) {',
           'if (button.floating ?? localSettings.virtual_gamepad_joystick === 1) {', 2)])
sub(G, r"(left: 0,\s+top: 0,\s+zIndex: 9,)", lambda m: m[1] + " opacity: button.ghost ? 0 : 1,")
patch(G, [("        if (button.name === 'DPad') {", """        const o = button.ghost ? 0 : opacity;
        if (button.combo) {
          return (
            <ComboButton key={button.id} button={button} opacity={o}
              onPressIn={handlePressIn} onPressOut={handlePressOut} />
          );
        }
        if (button.name === 'RightStick' && lookOn &&
            (button.floating ?? localSettings.virtual_gamepad_joystick === 1)) {
          return null;
        }
        if (button.name === 'DPad') {""", 1)])

V = C + 'VirtualGamepad.tsx'
sub(V, r"  onStickMove,\n\}\) => \{", "  onStickMove,\n  lookOn = false,\n}: any) => {")
sub(V, r"(right: 0,\s+top: 0,\s+zIndex: 9,)", lambda m: m[1] + " display: lookOn ? 'none' : 'flex',")

# Editor
sub(E, r"(import GamepadButton from[^\n]*\n)", lambda m: m[1] + "import {ComboFace} from './XLite';\nimport {ScrollView} from 'react-native';\n")
sub(E, r"  show\?: boolean;\n", "  show?: boolean;\n  ghost?: boolean;\n  floating?: boolean;\n  combo?: string[];\n  sequence?: boolean;\n")
patch(E, [
    ('  const handleReset = () => {', """  const [showCombo, setShowCombo] = React.useState(false);
  const [picked, setPicked] = React.useState<string[]>([]);
  const [sequence, setSequence] = React.useState(false);

  const change = (data: Partial<ButtonConfig>) =>
    setButtons(buttons.map(b =>
      (b.id ?? b.name) === currentButton ? {...b, ...data} : b));

  const handleMode = (mode: string) => {
    if (mode === 'off' && selected?.id) {
      handleRemove();
      return;
    }
    change({show: mode !== 'off', ghost: mode === 'ghost'});
    setReloadKey(Date.now());
  };

  const handleCombo = () => {
    const {width, height} = Dimensions.get('window');
    setButtons([...buttons, {name: 'Combo', id: `Combo#${Date.now()}`, combo: picked,
      sequence, x: width / 2, y: height / 2, scale: 1, show: true}]);
    setShowCombo(false);
    setPicked([]);
    setReloadKey(Date.now());
  };

  const handleReset = () => {""", 1),
    ('          <Button mode="text" onPress={onCancel}',
     '''          <Button mode="outlined" onPress={() => setShowCombo(true)}
            style={styles.actionButton}>
            Combo
          </Button>
          <Button mode="text" onPress={onCancel}''', 1),
    ('        {renderButtonOptions()}\n', """        {renderButtonOptions()}
        <Portal>
          <Modal visible={showCombo} onDismiss={() => setShowCombo(false)}
            contentContainerStyle={styles.modal}>
            <Card>
              <Card.Content>
                <Text>Urutan: {picked.join(sequence ? ' > ' : ' + ') || 'pilih tombol'}</Text>
                <ScrollView style={{maxHeight: 160}}>
                  <View style={{flexDirection: 'row', flexWrap: 'wrap'}}>
                    {['A', 'B', 'X', 'Y', 'LeftTrigger', 'RightTrigger', 'LeftShoulder',
                      'RightShoulder', 'LeftThumb', 'RightThumb', 'DPadUp', 'DPadDown',
                      'DPadLeft', 'DPadRight'].map(n => (
                      <Button key={n} compact
                        mode={picked.includes(n) ? 'contained' : 'text'}
                        onPress={() => setPicked(picked.includes(n)
                          ? picked.filter(p => p !== n) : [...picked, n])}>
                        {n}
                      </Button>
                    ))}
                  </View>
                </ScrollView>
                <Button onPress={() => setSequence(!sequence)}>
                  {sequence ? 'Berurutan (tahan dulu)' : 'Ditekan bersamaan'}
                </Button>
                <Button mode="contained" disabled={picked.length < 2} onPress={handleCombo}>
                  Buat combo
                </Button>
              </Card.Content>
            </Card>
          </Modal>
        </Portal>
""", 1),
    ('renderColor="white"', "renderColor={button.show === false ? 'gray' : 'white'}", 1),
    ('''          if (!button.show) {
            return null;
          }
''', '', 1),
    ('<View style={{opacity: button.show === false ? 0.3 : 1}}>',
     '<View style={{opacity: button.show === false ? 0.2 : button.ghost ? 0.5 : 1}}>', 1),
])
FACE = lambda m: "{button.combo ? <ComboFace button={button} /> : " + m[0] + "}"
sub(E, r"<GamepadButton\s+name=\{button\.name\}[^>]*?/>", FACE)
# ganti pilihan Show/Hide dan tombol gandaan
sub(E, r"<View style=\{styles\.title\}>\s+<Text>\{t\('ShowTitle'\)\}[\s\S]*?Hapus gandaan\s+</Button>\s+\)\}",
    """<ScrollView style={{maxHeight: 220}}>
                <RadioButton.Group onValueChange={handleMode}
                  value={selected?.show === false ? 'off' : selected?.ghost ? 'ghost' : 'on'}>
                  <RadioButton.Item label="Tampil" value="on" />
                  <RadioButton.Item label="Sembunyi (tetap aktif)" value="ghost" />
                  <RadioButton.Item label="Hapus" value="off" />
                </RadioButton.Group>
                {selected?.name.endsWith('Stick') && (
                  <>
                    <Button mode={selected.floating === false ? 'contained' : 'outlined'}
                      onPress={() => change({floating: false})}>
                      Analog tetap
                    </Button>
                    <Button mode={selected.floating === true ? 'contained' : 'outlined'}
                      onPress={() => change({floating: true})}>
                      Analog bergerak
                    </Button>
                  </>
                )}
                {selected && !selected.name.endsWith('Stick') && (
                  <Button mode="contained" onPress={handleDuplicate}>
                    Gandakan tombol
                  </Button>
                )}
              </ScrollView>""")

# Halaman editor di Pengaturan harus bisa menampilkan combo
M = 'src/pages/CustomGamepad.tsx'
sub(M, r"(import GamepadButton from[^\n]*\n)", lambda m: m[1] + "import {ComboFace} from '../components/XLite';\n")
sub(M, r"<GamepadButton\s+name=\{button\.name\}[^>]*?/>", FACE)

# Layar permainan
N = 'src/pages/NativeStream.tsx'
sub(N, r"(import NativeTouchOverlay from[^\n]*\n)",
    lambda m: m[1] + "import {LookZone, XLitePanel} from '../components/XLite';\n")
patch(N, [
    ('  const [touchMode, setTouchMode]', '''  const [xlPanel, setXlPanel] = React.useState(false);
  const [touchMode, setTouchMode]''', 1),
    ('  const renderVirtualGamepad = () => {', '''  const xl: any = settings;
  const xlSharp = xl.xl_sharp ?? 0;
  const xlBright = xl.xl_bright ?? 0;
  const xlContrast = xl.xl_contrast ?? 100;
  const xlSat = xl.xl_sat ?? 100;
  const xlAdjust =
    xlSharp > 0 || xlBright !== 0 || xlContrast !== 100 || xlSat !== 100;
  const lookOn = xl.xl_look !== false;
  const changeXl = (data: any) => {
    const next = {...settings, ...data};
    saveSettings(next);
    setSettings(next);
  };

  const renderVirtualGamepad = () => {''', 1),
    ('          onStickMove={handleStickMove}\n          refreshKey',
     '          onStickMove={handleStickMove}\n          lookOn={lookOn}\n          refreshKey', 1),
    ('''        <VirtualGamepad
          opacity''', '''        <VirtualGamepad
          lookOn={lookOn}
          opacity''', 1),
    ('''          fsrEnabled={useFsrRenderer}
          fsrSharpness={fsrSharpness}
          enhancementMode={imageEnhancementMode}
        />''', '''          fsrEnabled={useFsrRenderer || xlAdjust}
          fsrSharpness={xlSharp > 0 ? xlSharp / 5 : fsrSharpness}
          enhancementMode={xlSharp > 0 ? 'sharp' : imageEnhancementMode}
          {...{xlBrightness: xlBright / 100, xlContrast: xlContrast / 100,
            xlSaturation: xlSat / 100}}
        />''', 1),
    ('      {renderVirtualGamepad()}\n', '''      {lookOn && showVirtualGamepad && !touchMode && !portraitMode &&
        !isInPictureInPicture && (
          <LookZone sens={xl.xl_sens ?? 2} onMove={handleStickMove} />
        )}

      {renderVirtualGamepad()}

      {!portraitMode && !loading && !isInPictureInPicture && (
        <View style={{position: 'absolute', top: 0, left: '50%', marginLeft: 24, zIndex: 20}}>
          <IconButton icon="tune" iconColor="#fff" size={24} style={{opacity: 0.45}}
            onPress={() => setXlPanel(v => !v)} />
        </View>
      )}
      {xlPanel && !isInPictureInPicture && (
        <XLitePanel settings={xl} onChange={changeXl} onClose={() => setXlPanel(false)} />
      )}
''', 1),
])

# Warna: tambahkan ke shader tahap akhir
shaders = [f for f in glob.glob('android/app/src/main/assets/fsr/*/*fragment.glsl') if 'easu' not in f]
for f in shaders:
    s = open(f, encoding='utf-8').read()
    out = 'fragColor' if re.search(r'out\s+vec4\s+fragColor\s*;', s) else 'gl_FragColor'
    s, n = re.subn(r'void main\s*\(\s*(?:void)?\s*\)', 'void xlBase()', s)
    if n != 1:
        raise SystemExit(f'PATCH GAGAL {f}')
    s += """
uniform float xlBright;
uniform float xlContrast;
uniform float xlSat;
void main() {
  xlBase();
  vec3 c = (%s.rgb - 0.5) * xlContrast + 0.5 + xlBright;
  c = mix(vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))), c, xlSat);
  %s.rgb = clamp(c, 0.0, 1.0);
}
""" % (out, out)
    open(f, 'w', encoding='utf-8').write(s)

J = 'android/app/src/main/java/com/'
patch(J + 'xstreaming/fsr/FsrVideoProcessor.java', [
    ('rcas.bindAttributesAndUniforms();', 'xlColor(rcas);\n            rcas.bindAttributesAndUniforms();', 1),
    ('program.bindAttributesAndUniforms();', 'xlColor(program);\n            program.bindAttributesAndUniforms();', 3),
    ('    public void setSharpness(float value) {', """    public static volatile float xlBright = 0f;
    public static volatile float xlContrast = 1f;
    public static volatile float xlSat = 1f;

    private static void xlColor(GlProgram p) {
        p.setFloatUniform("xlBright", xlBright);
        p.setFloatUniform("xlContrast", xlContrast);
        p.setFloatUniform("xlSat", xlSat);
    }

    public void setSharpness(float value) {""", 1),
])
props = ''
for name, field, default in (('xlBrightness', 'xlBright', 0), ('xlContrast', 'xlContrast', 1),
                             ('xlSaturation', 'xlSat', 1)):
    props += f"""    @ReactProp(name = "{name}", defaultFloat = {default}f)
    public void set_{name}(RTCFsrVideoView view, float value) {{
        com.xstreaming.fsr.FsrVideoProcessor.{field} = value;
    }}

"""
patch(J + 'oney/WebRTCModule/RTCFsrVideoViewManager.java', [
    ('    @ReactProp(name = "enhancementMode")', props + '    @ReactProp(name = "enhancementMode")', 1),
])
print('PATCH OK,', len(shaders), 'shader')
