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
    ('      {renderVirtualGamepad()}\n', '''      {renderVirtualGamepad()}

      {!Platform.isTV && !loading && !isInPictureInPicture && (
        <View
          style={{position: 'absolute', top: 0, left: '50%', marginLeft: -24, zIndex: 20}}>
          <IconButton
            icon="gesture-tap"
            iconColor="#fff"
            size={24}
            style={{opacity: touchMode ? 1 : 0.3}}
            onPress={() => {
              ToastAndroid.show(
                touchMode ? 'Sentuhan native: MATI' : 'Sentuhan native: NYALA',
                ToastAndroid.SHORT,
              );
              setTouchMode(!touchMode);
            }}
          />
        </View>
      )}
''', 1),
])
# ===== Tahap 2: combo, sembunyi/hapus, analog per sisi, geser kamera, gambar =====
import glob

XLITE = r"""import React from 'react';
import {View, Text, StyleSheet, ScrollView, TouchableOpacity, Image,
  requireNativeComponent} from 'react-native';
import {SKINS} from './XLSkins';
import Slider from '@react-native-community/slider';
import {getSettings} from '../store/settingStore';

const short: any = {LeftTrigger: 'LT', RightTrigger: 'RT', LeftShoulder: 'LB',
  RightShoulder: 'RB', LeftThumb: 'L3', RightThumb: 'R3', DPadUp: '↑',
  DPadDown: '↓', DPadLeft: '←', DPadRight: '→'};

// Area sentuh native: tiap area hanya menerima jarinya sendiri, walau jari lain
// sedang menahan analog atau tombol.
export const TouchArea: any = requireNativeComponent('XLiteTouchView');

export const isOutline = () => (getSettings() as any).xl_outline !== false;
export const outlineBox = () =>
  isOutline() ? {borderWidth: 2, borderColor: 'rgba(255,255,255,0.9)'} : null;
export const outlineStick = () =>
  isOutline() ? {backgroundColor: 'transparent'} : null;

const autoSkin: any = {A: 'aksi_a', B: 'aksi_b', X: 'aksi_x', Y: 'aksi_y',
  LeftShoulder: 'bahu_lb', RightShoulder: 'bahu_rb', LeftTrigger: 'bahu_lt',
  RightTrigger: 'bahu_rt', LeftThumb: 'stik_ls', RightThumb: 'stik_rs',
  View: 'sistem_view', Menu: 'sistem_menu', DPad: 'dpad_default',
  DPadUp: 'arah_up', DPadDown: 'arah_down', DPadLeft: 'arah_left', DPadRight: 'arah_right'};

const memberName = (b: any) => (b.combo && b.combo.length === 1 ? b.combo[0] : b.name);
const skinsFor = (b: any) => {
  if (b.combo && b.combo.length > 1) {
    return SKINS.filter(n => !n.startsWith('dpad_'));
  }
  const auto = autoSkin[memberName(b)];
  return auto ? SKINS.filter(n => n.startsWith(auto.split('_')[0] + '_')) : [];
};
const withAutoSkin = (b: any) => {
  const auto = autoSkin[memberName(b)];
  return auto && SKINS.includes(auto) ? {...b, skin: auto} : b;
};

export const XLSkin = ({button}: any) => {
  const name = memberName(button);
  const base = button.combo ? 60 : name === 'DPad' ? button.width ?? 160
    : ['A', 'B', 'X', 'Y'].includes(name) ? 60 : 50;
  const size = base * (button.scale ?? 1);
  return <Image source={{uri: 'xlskin_' + button.skin}} style={{width: size, height: size}} />;
};

export const XLButtonOptions = ({selected, buttons, setButtons, onClose}: any) => {
  if (!selected) {
    return null;
  }
  const key = (b: any) => b.id ?? b.name;
  const change = (data: any) =>
    setButtons(buttons.map((b: any) => (key(b) === key(selected) ? {...b, ...data} : b)));
  const all = (fn: any) => setButtons(buttons.map(fn));
  const list = skinsFor(selected);
  const action = (title: string, onPress: any) => (
    <TouchableOpacity style={styles.option} onPress={onPress}>
      <Text style={styles.label}>{title}</Text>
    </TouchableOpacity>
  );
  const split = () => {
    const names = [['DPadUp', 55, 0], ['DPadLeft', 0, 55], ['DPadRight', 110, 55],
      ['DPadDown', 55, 110]] as const;
    setButtons([
      ...buttons.map((b: any) => (b.name === 'DPad' ? {...b, show: false} : b)),
      ...names.map(([n, dx, dy], i) => ({name: 'Combo', id: `Combo#${Date.now()}${i}`,
        combo: [n], x: selected.x + dx, y: selected.y + dy, scale: 1, show: true})),
    ]);
    onClose();
  };
  return (
    <View>
      <Text style={styles.label}>
        Opasitas tombol ini:{' '}
        {selected.alpha === undefined ? 'ikut global' : Math.round(selected.alpha * 100) + '%'}
      </Text>
      <Slider minimumValue={5} maximumValue={100} step={5}
        value={Math.round((selected.alpha ?? (getSettings().virtual_gamepad_opacity ?? 0.7)) * 100)}
        onSlidingComplete={(v: number) => change({alpha: v / 100})} />
      {selected.alpha !== undefined && action('Pakai opasitas ini untuk semua tombol',
        () => all((b: any) => ({...b, alpha: selected.alpha})))}
      {action('Semua tombol ikut opasitas global',
        () => all(({alpha, ...b}: any) => b))}
      {selected.name === 'DPad' && action('Pisah jadi 4 tombol arah', split)}
      {list.length > 0 && (
        <>
          <Text style={styles.label}>Skin tombol ini</Text>
          <ScrollView horizontal>
            <TouchableOpacity style={[styles.thumb, !selected.skin && styles.picked]}
              onPress={() => change({skin: undefined})}>
              <Text style={styles.label}>Tanpa{'\n'}skin</Text>
            </TouchableOpacity>
            {list.map(n => (
              <TouchableOpacity key={n}
                style={[styles.thumb, selected.skin === n && styles.picked]}
                onPress={() => change({skin: n})}>
                <Image source={{uri: 'xlskin_' + n}} style={{width: 52, height: 52}} />
              </TouchableOpacity>
            ))}
          </ScrollView>
        </>
      )}
      {SKINS.length === 0 && <Text style={styles.label}>Belum ada skin (skins.zip)</Text>}
      {SKINS.length > 0 && action('Pasang skin otomatis ke semua tombol', () => all(withAutoSkin))}
      {SKINS.length > 0 && action('Lepas semua skin', () => all(({skin, ...b}: any) => b))}
    </View>
  );
};

export const ComboFace = ({button}: any) => {
  if (button.skin) {
    return <XLSkin button={button} />;
  }
  const size = 60 * (button.scale ?? 1);
  return (
    <View style={[styles.face, {width: size, height: size, borderRadius: size / 2},
      isOutline() && {backgroundColor: 'transparent'}]}>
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
  const finger = React.useRef<number | null>(null);
  const [down, setDown] = React.useState(false);
  const touch = (e: any) => {
    const t = e.nativeEvent;
    if (t.type === 'down' && finger.current === null) {
      finger.current = t.id;
      setDown(true);
      start();
    } else if (t.type === 'up' && t.id === finger.current) {
      finger.current = null;
      setDown(false);
      end();
    }
  };
  return (
    <View
      style={{position: 'absolute', zIndex: 10, left: button.x, top: button.y, opacity}}>
      <View style={{transform: [{scale: down ? 0.88 : 1}]}}>
        <ComboFace button={button} />
      </View>
      <TouchArea style={StyleSheet.absoluteFill} onXlTouch={touch} />
    </View>
  );
};

const useLook = (sens: number, onMove: any) => {
  const last = React.useRef<any>(null);
  const timer = React.useRef<any>(null);
  const stop = () => onMove('right', {x: 0, y: 0});
  React.useEffect(() => () => {
    clearTimeout(timer.current);
    stop();
  }, []);
  const touch = (e: any) => {
    const t = e.nativeEvent;
    if (t.type === 'down') {
      if (!last.current) {
        last.current = {id: t.id, x: t.x, y: t.y};
      }
      return;
    }
    if (!last.current || t.id !== last.current.id) {
      return;
    }
    if (t.type === 'up') {
      last.current = null;
      clearTimeout(timer.current);
      stop();
      return;
    }
    const dx = t.x - last.current.x;
    const dy = t.y - last.current.y;
    const d = Math.hypot(dx, dy);
    if (d < 0.3) {
      return;
    }
    last.current = {id: t.id, x: t.x, y: t.y};
    const power = Math.min(1, 0.2 + d * sens * 0.04);
    onMove('right', {x: (dx / d) * power, y: (dy / d) * power});
    clearTimeout(timer.current);
    timer.current = setTimeout(stop, 60);
  };
  return touch;
};

export const LookZone = ({sens, onMove}: any) => (
  <TouchArea style={StyleSheet.absoluteFill} onXlTouch={useLook(sens, onMove)} />
);

// Mode sentuh: jari yang turun saat analog kiri dipakai menjadi kamera,
// selain itu diteruskan ke game sebagai sentuhan native.
export const LookGate = ({walking, sens, onMove, children}: any) => {
  const look = useLook(sens, onMove);
  const mine = React.useRef<number | null>(null);
  return children((e: any) => {
    const t = e.nativeEvent;
    if (t.type === 'down' && mine.current === null && walking.current) {
      mine.current = t.id;
    }
    if (t.id !== mine.current) {
      return false;
    }
    look(e);
    if (t.type === 'up') {
      mine.current = null;
    }
    return true;
  });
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
      <Text style={styles.label}>
        Opasitas semua tombol: {Math.round((settings.virtual_gamepad_opacity ?? 0.7) * 100)}%
      </Text>
      <Slider minimumValue={5} maximumValue={100} step={5}
        value={Math.round((settings.virtual_gamepad_opacity ?? 0.7) * 100)}
        onSlidingComplete={(v: number) => onChange({virtual_gamepad_opacity: v / 100})} />
      <TouchableOpacity style={styles.btn}
        onPress={() => onChange({xl_outline: settings.xl_outline === false})}>
        <Text style={styles.label}>
          Tampilan tombol: {settings.xl_outline === false ? 'PENUH' : 'GARIS'}
        </Text>
      </TouchableOpacity>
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
  option: {padding: 8, marginVertical: 3, borderRadius: 6,
    backgroundColor: 'rgba(255,255,255,0.15)'},
  thumb: {width: 60, height: 60, marginRight: 6, borderRadius: 8, borderWidth: 2,
    borderColor: 'transparent', alignItems: 'center', justifyContent: 'center'},
  picked: {borderColor: '#4ade80'},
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
           'if (!(button.name === \'RightStick\' && lookOn) && (button.floating ?? localSettings.virtual_gamepad_joystick === 1)) {', 2)])
sub(G, r"(left: 0,\s+top: 0,\s+zIndex: 9,)", lambda m: m[1] + " opacity: button.ghost ? 0 : 1,")
patch(G, [("        if (button.name === 'DPad') {", """        const o = button.ghost ? 0 : opacity;
        if (button.combo) {
          return (
            <ComboButton key={button.id} button={button} opacity={o}
              onPressIn={handlePressIn} onPressOut={handlePressOut} />
          );
        }
        if (button.name === 'DPad') {""", 1)])

V = C + 'VirtualGamepad.tsx'
sub(V, r"  onStickMove,\n\}\) => \{", "  onStickMove,\n  lookOn = false,\n}: any) => {")
sub(V, r"(right: 0,\s+top: 0,\s+zIndex: 9,)", lambda m: m[1] + " display: lookOn ? 'none' : 'flex',")

sub(V, r"settings\.virtual_gamepad_joystick === 0 \?(?= \(\s+<View style=\{\[styles\.button, styles\.rightJs)",
    "settings.virtual_gamepad_joystick === 0 || lookOn ?")

# Ketajaman dibuat jauh lebih kuat
S = 'android/app/src/main/assets/fsr/2.0/adaptive_sharpen_fragment.glsl'
patch(S, [
    ('* 0.65 * edgeWeight;', '* 1.6 * mix(0.6, 1.0, edgeWeight);', 1),
    ('localMin - vec3(0.02), localMax + vec3(0.02)',
     'localMin - vec3(0.02 + sharpness * 0.12), localMax + vec3(0.02 + sharpness * 0.12)', 1),
])

# Editor
sub(E, r"(import GamepadButton from[^\n]*\n)", lambda m: m[1] + "import {ComboFace} from './XLite';\nimport {ScrollView} from 'react-native';\n")
sub(E, r"  show\?: boolean;\n", "  show?: boolean;\n  ghost?: boolean;\n  floating?: boolean;\n  combo?: string[];\n  sequence?: boolean;\n")
patch(E, [
    ('  const [reloadKey, setReloadKey] = React.useState(Date.now());\n',
     """  const [reloadKey, setReloadKey] = React.useState(Date.now());
  const [showCombo, setShowCombo] = React.useState(false);
  const [picked, setPicked] = React.useState<string[]>([]);
  const [sequence, setSequence] = React.useState(false);

""", 1),
    ('  const handleReset = () => {', """  const change = (data: Partial<ButtonConfig>) =>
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
# ===== Tahap 3: sentuhan native bersama tombol, ukuran analog, preview editor =====
# Layar sentuh native memakai area sentuh native
T = 'src/components/NativeTouchOverlay.tsx'
patch(T, [
    ("import type {PointerWireData} from '../webrtc/Channel/Input';\n",
     "import type {PointerWireData} from '../webrtc/Channel/Input';\nimport {TouchArea} from './XLite';\n", 1),
])
sub(T, r"    <View\s+style=\{styles\.overlay\}[\s\S]*?onTouchCancel=\{onTouchEnd\}\s+/>", """    <View
      style={styles.overlay}
      pointerEvents={enabled ? 'auto' : 'none'}
      onLayout={onLayout}>
      {enabled && (
        <TouchArea
          style={styles.overlay}
          onXlTouch={(e: any) => {
            if (intercept?.(e)) {
              return;
            }
            const t = e.nativeEvent;
            const event: any = {nativeEvent: {changedTouches: [
              {identifier: t.id, locationX: t.x, locationY: t.y}]}};
            emitChangedTouches(event, t.type === 'down' ? 'pointerdown'
              : t.type === 'move' ? 'pointermove' : 'pointerup');
          }}
        />
      )}
    </View>""")

# saat sentuhan native nyala, analog selalu tetap supaya layar tidak tertutup
patch(N, [
    ('          lookOn={lookOn}\n          refreshKey',
     '          lookOn={lookOn}\n          fixed={touchMode}\n          refreshKey', 1),
    ('          lookOn={lookOn}\n          opacity',
     '          lookOn={lookOn || touchMode}\n          fixed={touchMode}\n          opacity', 1),
])
patch(V, [
    ('  lookOn = false,\n}: any) => {', '  lookOn = false,\n  fixed = false,\n}: any) => {', 1),
    ('settings.virtual_gamepad_joystick === 1 ? (', 'settings.virtual_gamepad_joystick === 1 && !fixed ? (', 2),
    ('settings.virtual_gamepad_joystick === 0 ? (', 'settings.virtual_gamepad_joystick === 0 || fixed ? (', 1),
])
patch(G, [
    ('  lookOn?: boolean;\n', '  lookOn?: boolean;\n  fixed?: boolean;\n', 1),
    ('  lookOn = false,\n', '  lookOn = false,\n  fixed = false,\n', 1),
    ("if (!(button.name === 'RightStick' && lookOn) && (", "if (!fixed && !(button.name === 'RightStick' && lookOn) && (", 2),
])
# ukuran analog tetap mengikuti slider
sub(G, r"<View style=\{styles\.(leftJs|rightJs)\}>\s+<AnalogStick\s+style=\{styles\.analogStick\}\s+radius=\{140\}\s+handleRadius=\{80\}",
    lambda m: """<View style={[styles.%s, {width: 120 * (button.scale ?? 1),
                  height: 120 * (button.scale ?? 1), borderRadius: 60 * (button.scale ?? 1)}]}>
                  <AnalogStick
                    style={[styles.analogStick, {width: 200 * (button.scale ?? 1),
                      height: 200 * (button.scale ?? 1), borderRadius: 100 * (button.scale ?? 1)}]}
                    radius={140 * (button.scale ?? 1)}
                    handleRadius={80 * (button.scale ?? 1)}""" % m[1], 2)

for f in (E, M):
    # slider ukuran juga untuk analog
    sub(f, r"\{currentButton !== 'LeftStick' &&\s+currentButton !== 'RightStick' && \(", "{(")
    sub(f, r"renderSize=\{100\}", "renderSize={120 * (button.scale ?? 1)}")
    sub(f, r"setCurrentScale\(1\);", "setCurrentScale(button.scale || 1);")

# ukuran tombol di editor disamakan dengan di dalam game
patch('src/components/CustomGamepad/Button.tsx', [
    ('  width = 40,\n  height = 40,', '  width = 50,\n  height = 50,', 1),
    ('    width = 100;\n    height = 100;', '    width = 60;\n    height = 60;', 1),
    ('    width = 80;\n    height = 80;', '    width = 60;\n    height = 60;', 1),
])

# komponen native area sentuh
TC = J + 'xstreaming/touchcontrols/'
open(TC + 'XLiteTouchView.java', 'w', encoding='utf-8').write("""package com.xstreaming.touchcontrols;

import android.content.Context;
import android.view.MotionEvent;
import android.view.View;

import com.facebook.react.bridge.Arguments;
import com.facebook.react.bridge.ReactContext;
import com.facebook.react.bridge.WritableMap;
import com.facebook.react.uimanager.events.RCTEventEmitter;

public class XLiteTouchView extends View {
    public XLiteTouchView(Context context) {
        super(context);
    }

    private void send(String type, MotionEvent event, int index) {
        float density = getResources().getDisplayMetrics().density;
        WritableMap data = Arguments.createMap();
        data.putString("type", type);
        data.putInt("id", event.getPointerId(index));
        data.putDouble("x", event.getX(index) / density);
        data.putDouble("y", event.getY(index) / density);
        ((ReactContext) getContext()).getJSModule(RCTEventEmitter.class)
                .receiveEvent(getId(), "topXlTouch", data);
    }

    @Override
    public boolean onTouchEvent(MotionEvent event) {
        int action = event.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN) {
            send("down", event, event.getActionIndex());
        } else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_POINTER_UP) {
            send("up", event, event.getActionIndex());
        } else if (action == MotionEvent.ACTION_MOVE || action == MotionEvent.ACTION_CANCEL) {
            for (int i = 0; i < event.getPointerCount(); i++) {
                send(action == MotionEvent.ACTION_MOVE ? "move" : "up", event, i);
            }
        }
        return true;
    }
}
""")
open(TC + 'XLiteTouchViewManager.java', 'w', encoding='utf-8').write("""package com.xstreaming.touchcontrols;

import androidx.annotation.NonNull;

import com.facebook.react.common.MapBuilder;
import com.facebook.react.uimanager.SimpleViewManager;
import com.facebook.react.uimanager.ThemedReactContext;

import java.util.Map;

public class XLiteTouchViewManager extends SimpleViewManager<XLiteTouchView> {
    @NonNull
    @Override
    public String getName() {
        return "XLiteTouchView";
    }

    @NonNull
    @Override
    protected XLiteTouchView createViewInstance(@NonNull ThemedReactContext context) {
        return new XLiteTouchView(context);
    }

    @Override
    public Map<String, Object> getExportedCustomDirectEventTypeConstants() {
        return MapBuilder.<String, Object>builder()
                .put("topXlTouch", MapBuilder.of("registrationName", "onXlTouch"))
                .build();
    }
}
""")
patch(TC + 'ButtonViewPackage.java', [
    ('new DPadViewManager()', 'new DPadViewManager(),\n            new XLiteTouchViewManager()', 1),
])
# ===== Tahap 4: dua jari di mode sentuh, kamera sambil jalan, tombol model garis =====
patch(T, [
    ('  onPointerInput?: (event: PointerWireData) => void;\n};',
     '  onPointerInput?: (event: PointerWireData) => void;\n  intercept?: (event: any) => boolean;\n};', 1),
    ('  onPointerInput,\n}: NativeTouchOverlayProps', '  onPointerInput,\n  intercept,\n}: NativeTouchOverlayProps', 1),
])
# Area sentuh harus satu wadah dengan tombol. Kalau terpisah, Android memberikan
# jari kedua ke wadah tombol selama jari pertama menahan analog.
for f in (G, V):
    patch(f, [('<View style={styles.wrap} pointerEvents="box-none">\n',
               '<View style={styles.wrap} pointerEvents="box-none">\n      {background}\n', 1)])
patch(G, [
    ('  fixed?: boolean;\n', '  fixed?: boolean;\n  background?: any;\n', 1),
    ('  fixed = false,\n', '  fixed = false,\n  background,\n', 1),
])
patch(V, [('  fixed = false,\n}: any) => {', '  fixed = false,\n  background,\n}: any) => {', 1)])

patch(N, [
    ("import {LookZone, XLitePanel} from '../components/XLite';",
     "import {LookZone, LookGate, XLitePanel} from '../components/XLite';", 1),
    ('  const [xlPanel, setXlPanel] = React.useState(false);\n',
     '  const [xlPanel, setXlPanel] = React.useState(false);\n  const walking = React.useRef(false);\n', 1),
    ('      gpState.LeftThumbXAxis = Number(leveledX);\n',
     '      walking.current = Math.hypot(Number(leveledX), Number(leveledY)) > 0.2;\n'
     '      gpState.LeftThumbXAxis = Number(leveledX);\n', 1),
    ('    const useCustomVirtualGamepad =', """    const touchLayer = (intercept?: any) => (
      <NativeTouchOverlay
        enabled={true}
        videoFormat={video_format}
        onPointerInput={handleNativePointerInput}
        intercept={intercept}
      />
    );
    const background = touchMode ? (
      lookOn ? (
        <LookGate walking={walking} sens={xl.xl_sens ?? 2} onMove={handleStickMove}>
          {touchLayer}
        </LookGate>
      ) : touchLayer()
    ) : lookOn ? (
      <LookZone sens={xl.xl_sens ?? 2} onMove={handleStickMove} />
    ) : null;
    const style = xl.xl_outline !== false ? 'garis' : 'penuh';
    const useCustomVirtualGamepad =""", 1),
    ('        <CustomVirtualGamepad\n', '        <CustomVirtualGamepad\n          key={style}\n          background={background}\n', 1),
    ('        <VirtualGamepad\n', '        <VirtualGamepad\n          key={style}\n          background={background}\n', 1),
])
sub(N, r"      \{lookOn && showVirtualGamepad && !touchMode && !portraitMode &&[\s\S]*?\)\}\n\n", "")

# komponen analog, tombol, D-pad meneruskan pilihan gaya ke kode native
patch('src/components/ButtonView.tsx', [
    ("} from 'react-native';\n", "} from 'react-native';\nimport {isOutline} from './XLite';\n", 1),
    ('      {...rest}\n', '      {...rest}\n      {...({xlOutline: isOutline()} as any)}\n', 1),
])
patch('src/components/DPadView.tsx', [
    ("} from 'react-native';\n", "} from 'react-native';\nimport {isOutline} from './XLite';\n", 1),
    ('      {...rest}\n', '      {...rest}\n      {...({xlOutline: isOutline()} as any)}\n', 1),
])
patch('src/components/AnalogStick/index.jsx', [
    ("import {requireNativeComponent} from 'react-native';\n",
     "import {requireNativeComponent} from 'react-native';\nimport {isOutline} from '../XLite';\n", 1),
    ('      {...props}\n', '      {...props}\n      xlOutline={isOutline()}\n', 1),
])
sub(G, r"(style=\{\[styles\.analogStick, \{[^}]*\}\])\}", lambda m: m[1][:-1] + ", outlineStick()]}", 2)
sub(G, r"(borderRadius: 60 \* \(button\.scale \?\? 1\))\}\]\}", lambda m: m[1] + "}, outlineBox()]}", 2)
patch(G, [("import {ComboButton} from './XLite';", "import {ComboButton, outlineBox, outlineStick} from './XLite';", 1)])
patch(V, [
    ('styles.leftJs, {opacity}]}', 'styles.leftJs, {opacity}, outlineBox()]}', 1),
    ('styles.rightJs, {opacity}]}', 'styles.rightJs, {opacity}, outlineBox()]}', 1),
    ('style={styles.analogStick}', 'style={[styles.analogStick, outlineStick()]}', 2),
])
sub(V, r"(import ButtonView from[^\n]*\n)", lambda m: m[1] + "import {outlineBox, outlineStick} from './XLite';\n")

# preview di editor mengikuti gaya garis
B = 'src/components/CustomGamepad/Button.tsx'
patch(B, [
    ("import {View} from 'react-native';", "import {View, Text} from 'react-native';\nimport {isOutline} from '../XLite';", 1),
    ('  return (\n    <View style={style}>', """  const label: any = {A: 'A', B: 'B', X: 'X', Y: 'Y', LeftTrigger: 'LT', RightTrigger: 'RT',
    LeftShoulder: 'LB', RightShoulder: 'RB', LeftThumb: 'L3', RightThumb: 'R3',
    View: '\u29c9', Nexus: 'XBOX', Menu: '\u2630', DPadUp: '\u2191', DPadDown: '\u2193',
    DPadLeft: '\u2190', DPadRight: '\u2192', DPad: '\u271a'};
  if (isOutline() && label[name]) {
    const size = Math.min(width, height) * scale;
    return (
      <View style={[style, {width: width * scale, height: height * scale,
        alignItems: 'center', justifyContent: 'center'}]}>
        <View style={{width: size, height: size, borderRadius: size / 2, borderWidth: 2,
          borderColor: '#fff', alignItems: 'center', justifyContent: 'center'}}>
          <Text style={{color: '#fff', fontWeight: 'bold', fontSize: size * 0.3}}>
            {label[name]}
          </Text>
        </View>
      </View>
    );
  }

  return (
    <View style={style}>""", 1),
])

open(TC + 'XLiteDraw.java', 'w', encoding='utf-8').write("""package com.xstreaming.touchcontrols;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Typeface;

final class XLiteDraw {
    private static final Paint PAINT = new Paint(Paint.ANTI_ALIAS_FLAG);

    private static Paint paint(Paint.Style style, int color, float width) {
        PAINT.reset();
        PAINT.setAntiAlias(true);
        PAINT.setStyle(style);
        PAINT.setColor(color);
        PAINT.setStrokeWidth(width);
        return PAINT;
    }

    // garis putih dengan tepi gelap tipis supaya tetap terbaca di layar terang
    private static void outline(Canvas canvas, Path path, float density) {
        canvas.drawPath(path, paint(Paint.Style.STROKE, 0x66000000, 4f * density));
        canvas.drawPath(path, paint(Paint.Style.STROKE, 0xFFFFFFFF, 2f * density));
    }

    static void ring(Canvas canvas, float x, float y, float radius, boolean pressed, float density) {
        if (pressed) {
            canvas.drawCircle(x, y, radius, paint(Paint.Style.FILL, 0x66FFFFFF, 0f));
        }
        Path path = new Path();
        path.addCircle(x, y, radius, Path.Direction.CW);
        outline(canvas, path, density);
    }

    private static void text(Canvas canvas, String label, float x, float y, float size) {
        Paint p = paint(Paint.Style.FILL, 0xFFFFFFFF, 0f);
        p.setTextSize(size);
        p.setTextAlign(Paint.Align.CENTER);
        p.setTypeface(Typeface.DEFAULT_BOLD);
        p.setShadowLayer(size * 0.15f, 0f, 0f, 0xFF000000);
        canvas.drawText(label, x, y - (p.ascent() + p.descent()) / 2f, p);
    }

    private static String label(String name) {
        if (name == null) {
            return "";
        }
        switch (name.replace("control_button_", "")) {
            case "lt": return "LT";
            case "rt": return "RT";
            case "lb": return "LB";
            case "rb": return "RB";
            case "a": return "A";
            case "b": return "B";
            case "x": return "X";
            case "y": return "Y";
            case "left_joystick_down": return "L3";
            case "right_joystick_down": return "R3";
            case "view": return "\\u29c9";
            case "xbox": return "XBOX";
            case "menu": return "\\u2630";
            case "up": return "\\u2191";
            case "down": return "\\u2193";
            case "left": return "\\u2190";
            case "right": return "\\u2192";
            default: return "";
        }
    }

    static void button(Canvas canvas, String name, int width, int height, boolean pressed, float density) {
        float radius = Math.min(width, height) / 2f - 2f * density;
        ring(canvas, width / 2f, height / 2f, radius, pressed, density);
        String label = label(name);
        text(canvas, label, width / 2f, height / 2f, radius * (label.length() > 2 ? 0.55f : 0.8f));
    }

    static void dpad(Canvas canvas, int width, int height,
                     boolean up, boolean down, boolean left, boolean right, float density) {
        float s = Math.min(width, height) - 4f * density;
        float x = (width - s) / 2f;
        float y = (height - s) / 2f;
        float a = s / 3f;
        Paint fill = paint(Paint.Style.FILL, 0x66FFFFFF, 0f);
        if (up) canvas.drawRect(x + a, y, x + 2 * a, y + a, fill);
        if (down) canvas.drawRect(x + a, y + 2 * a, x + 2 * a, y + s, fill);
        if (left) canvas.drawRect(x, y + a, x + a, y + 2 * a, fill);
        if (right) canvas.drawRect(x + 2 * a, y + a, x + s, y + 2 * a, fill);
        Path path = new Path();
        path.moveTo(x + a, y);
        path.lineTo(x + 2 * a, y);
        path.lineTo(x + 2 * a, y + a);
        path.lineTo(x + s, y + a);
        path.lineTo(x + s, y + 2 * a);
        path.lineTo(x + 2 * a, y + 2 * a);
        path.lineTo(x + 2 * a, y + s);
        path.lineTo(x + a, y + s);
        path.lineTo(x + a, y + 2 * a);
        path.lineTo(x, y + 2 * a);
        path.lineTo(x, y + a);
        path.lineTo(x + a, y + a);
        path.close();
        outline(canvas, path, density);
        float size = a * 0.6f;
        text(canvas, "\\u2191", x + s / 2f, y + a / 2f, size);
        text(canvas, "\\u2193", x + s / 2f, y + s - a / 2f, size);
        text(canvas, "\\u2190", x + a / 2f, y + s / 2f, size);
        text(canvas, "\\u2192", x + s - a / 2f, y + s / 2f, size);
    }
}
""")

SETTER = """
    private boolean xlOutline = false;

    public void setXlOutline(boolean value) {
        xlOutline = value;
        invalidate();
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
"""
ON_DRAW = '    @Override\n    protected void onDraw(Canvas canvas) {\n        super.onDraw(canvas);\n'
D = 'getResources().getDisplayMetrics().density'
patch(TC + 'ButtonView.java', [(ON_DRAW, SETTER + """        if (xlOutline) {
            XLiteDraw.button(canvas, buttonName, getWidth(), getHeight(), buttonPressed, %s);
            return;
        }
""" % D, 1)])
patch(TC + 'DPadView.java', [(ON_DRAW, SETTER + """        if (xlOutline) {
            XLiteDraw.dpad(canvas, getWidth(), getHeight(),
                    activeDirections.contains(Direction.UP), activeDirections.contains(Direction.DOWN),
                    activeDirections.contains(Direction.LEFT), activeDirections.contains(Direction.RIGHT),
                    %s);
            return;
        }
""" % D, 1)])
patch(TC + 'AnalogStickView.java', [(ON_DRAW, SETTER + """        if (xlOutline) {
            if (center != null) {
                float density = %s;
                XLiteDraw.ring(canvas, center.x, center.y, radius + handleRadius, false, density);
                XLiteDraw.ring(canvas, center.x + handlePosition.x * radius,
                        center.y + handlePosition.y * radius, handleRadius, true, density);
            }
            return;
        }
""" % D, 1)])
for name in ('ButtonView', 'DPadView', 'AnalogStickView'):
    sub(TC + name + 'Manager.java', r"(public class \w+ extends SimpleViewManager<\w+> \{\n)",
        lambda m: m[1] + """
    @com.facebook.react.uimanager.annotations.ReactProp(name = "xlOutline")
    public void setXlOutline(%s view, boolean value) {
        view.setXlOutline(value);
    }
""" % name)
# ===== Tahap 5: opasitas per tombol dan skin PNG =====
import os, zipfile
skins = []
if os.path.exists('skins.zip'):
    res = 'android/app/src/main/res/drawable-nodpi/'
    os.makedirs(res, exist_ok=True)
    with zipfile.ZipFile('skins.zip') as z:
        for item in z.namelist():
            base = os.path.basename(item).lower()
            if not re.fullmatch(r'(aksi|bahu|arah|stik|sistem|dpad)_[a-z0-9_]+\.png', base):
                if base:
                    print('::warning::skin dilewati (nama tidak sesuai):', item)
                continue
            open(res + 'xlskin_' + base, 'wb').write(z.read(item))
            skins.append(base[:-4])
else:
    print('::warning::skins.zip tidak ada, build tanpa skin')
open('src/components/XLSkins.ts', 'w', encoding='utf-8').write(
    'export const SKINS: string[] = %s;\n' % sorted(set(skins)))
print('SKIN:', len(skins))

patch(E, [
    ('  floating?: boolean;\n', '  floating?: boolean;\n  skin?: string;\n  alpha?: number;\n', 1),
    ("import {ComboFace} from './XLite';", "import {ComboFace, XLSkin, XLButtonOptions} from './XLite';", 1),
    ("<View style={{opacity: button.show === false ? 0.2 : button.ghost ? 0.5 : 1}}>",
     "<View style={{opacity: button.show === false ? 0.2 : button.ghost ? 0.5 : button.alpha ?? 1}}>", 1),
    ('{button.combo ? <ComboFace', '{button.skin ? <XLSkin button={button} /> : button.combo ? <ComboFace', 1),
    # seluruh isi jendela bisa digulir
    ('<ScrollView style={{maxHeight: 220}}>', '<View>', 1),
    ('              </ScrollView>\n            </Card.Content>\n          </Card>',
     """              </View>
              <XLButtonOptions selected={selected} buttons={buttons}
                setButtons={setButtons} onClose={() => setShowButtonModal(false)} />
            </Card.Content>
            </ScrollView>
          </Card>""", 1),
])
sub(E, r"<Card>\s+<Card\.Content>\s+(?=\{\(\s)", lambda m: """<Card>
            <ScrollView style={{maxHeight: Dimensions.get('window').height * 0.85}}>
            <Card.Content>
              """)
patch(M, [
    ("import {ComboFace} from '../components/XLite';", "import {ComboFace, XLSkin} from '../components/XLite';", 1),
    ('{button.combo ? <ComboFace', '{button.skin ? <XLSkin button={button} /> : button.combo ? <ComboFace', 1),
])

patch(G, [('const o = button.ghost ? 0 : opacity;',
           'const o = button.ghost ? 0 : button.alpha ?? opacity;', 1)])
sub(G, r"(<DPadView\s+key=\{button\.id \?\? button\.name\}\n)",
    lambda m: m[1] + "              {...({xlSkin: button.skin ?? ''} as any)}\n")
sub(G, r"(<GamepadButton\s+key=\{button\.id \?\? button\.name\}\n)",
    lambda m: m[1] + "              skin={button.skin}\n")
patch(C + 'CustomGamepad/GamepadButton.tsx', [
    ('  scale?: number;\n', '  scale?: number;\n  skin?: string;\n', 1),
    ('  scale = 1,\n', '  scale = 1,\n  skin,\n', 1),
    ('      buttonName={mappedButtonName}\n',
     "      buttonName={mappedButtonName}\n      {...({xlSkin: skin ?? ''} as any)}\n", 1),
])

# gambar skin di sisi native
patch(TC + 'XLiteDraw.java', [
    ('import android.graphics.Canvas;\n', """import android.content.Context;
import android.graphics.Canvas;
import android.graphics.drawable.Drawable;
""", 1),
    ('    static void ring(', """    static boolean skin(Context context, Canvas canvas, String name,
                        int width, int height, float scale) {
        if (name == null || name.isEmpty()) {
            return false;
        }
        int id = context.getResources().getIdentifier(
                "xlskin_" + name, "drawable", context.getPackageName());
        if (id == 0) {
            return false;
        }
        Drawable drawable = context.getDrawable(id);
        int half = (int) (Math.min(width, height) * scale / 2f);
        drawable.setBounds(width / 2 - half, height / 2 - half, width / 2 + half, height / 2 + half);
        drawable.draw(canvas);
        return true;
    }

    static void glow(Canvas canvas, float x, float y, float radius) {
        canvas.drawCircle(x, y, radius, paint(Paint.Style.FILL, 0x66FFFFFF, 0f));
    }

    static void ring(""", 1),
])
FIELD = """    private String xlSkin = "";

    public void setXlSkin(String value) {
        xlSkin = value == null ? "" : value;
        invalidate();
    }

    private boolean xlOutline = false;
"""
CALL = '        super.onDraw(canvas);\n        if (xlOutline) {\n'
patch(TC + 'ButtonView.java', [
    ('    private boolean xlOutline = false;\n', FIELD, 1),
    (CALL, """        super.onDraw(canvas);
        if (XLiteDraw.skin(getContext(), canvas, xlSkin, getWidth(), getHeight(),
                buttonPressed ? 0.86f : 1f)) {
            return;
        }
        if (xlOutline) {
""", 1),
])
patch(TC + 'DPadView.java', [
    ('    private boolean xlOutline = false;\n', FIELD, 1),
    (CALL, """        super.onDraw(canvas);
        if (XLiteDraw.skin(getContext(), canvas, xlSkin, getWidth(), getHeight(), 1f)) {
            float w = getWidth();
            float h = getHeight();
            float r = Math.min(w, h) * 0.13f;
            if (activeDirections.contains(Direction.UP)) XLiteDraw.glow(canvas, w / 2f, h * 0.18f, r);
            if (activeDirections.contains(Direction.DOWN)) XLiteDraw.glow(canvas, w / 2f, h * 0.82f, r);
            if (activeDirections.contains(Direction.LEFT)) XLiteDraw.glow(canvas, w * 0.18f, h / 2f, r);
            if (activeDirections.contains(Direction.RIGHT)) XLiteDraw.glow(canvas, w * 0.82f, h / 2f, r);
            return;
        }
        if (xlOutline) {
""", 1),
])
for name in ('ButtonView', 'DPadView'):
    sub(TC + name + 'Manager.java', r"(public class \w+ extends SimpleViewManager<\w+> \{\n)",
        lambda m: m[1] + """
    @com.facebook.react.uimanager.annotations.ReactProp(name = "xlSkin")
    public void setXlSkin(%s view, String value) {
        view.setXlSkin(value);
    }
""" % name)
print('PATCH OK,', len(shaders), 'shader')
