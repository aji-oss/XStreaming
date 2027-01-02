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

# ===== Tahap 6: skala gambar 0-100, ikon/panel/toolbar bisa digeser, tambah tombol =====
X = 'src/components/XLite.tsx'
patch(X, [
    ('requireNativeComponent} from', 'requireNativeComponent, Dimensions} from', 1),
    # 50 = normal. Kunci baru supaya nilai lama tidak salah terbaca
    ("""  ['xl_bright', 'Brightness', -30, 30, 0],
  ['xl_contrast', 'Kontras', 50, 150, 100],
  ['xl_sat', 'Saturasi', 0, 200, 100],
""", """  ['xl_bright2', 'Brightness', 0, 100, 50],
  ['xl_contrast2', 'Kontras', 0, 100, 50],
  ['xl_sat2', 'Saturasi', 0, 100, 50],
""", 1),
    ("""export const XLitePanel = ({settings, onChange, onClose}: any) => (
  <View style={styles.panel}>
    <ScrollView>
""", """export const XLitePanel = ({settings, onChange, onClose}: any) => {
  const screen = Dimensions.get('screen');
  const drag = useDrag(settings.xl_pos_panel, {x: screen.width - 290, y: 40},
    (p: any) => onChange({xl_pos_panel: p}));
  return (
  <View style={[styles.panel, {left: drag.at.x, top: drag.at.y, height: screen.height * 0.82}]}>
    <View style={styles.handle}>
      <Text style={styles.label}>⠿ Geser panel di sini</Text>
      <TouchArea style={StyleSheet.absoluteFill} onXlTouch={drag.touch} />
    </View>
    <ScrollView>
""", 1),
    ("""      <TouchableOpacity style={styles.btn} onPress={onClose}>
        <Text style={styles.label}>Tutup</Text>
      </TouchableOpacity>
    </ScrollView>
  </View>
);
""", """      <TouchableOpacity style={styles.btn}
        onPress={() => onChange({xl_pos_touch: null, xl_pos_tune: null, xl_pos_panel: null})}>
        <Text style={styles.label}>Kembalikan posisi ikon & panel</Text>
      </TouchableOpacity>
      <TouchableOpacity style={styles.btn} onPress={onClose}>
        <Text style={styles.label}>Tutup</Text>
      </TouchableOpacity>
    </ScrollView>
  </View>
  );
};
""", 1),
    ("""  panel: {position: 'absolute', top: 40, bottom: 20, right: 20, width: 260,
    padding: 10,""", """  handle: {paddingVertical: 10, marginBottom: 6, borderRadius: 6,
    backgroundColor: 'rgba(255,255,255,0.15)'},
  bar: {position: 'absolute', zIndex: 1001, alignItems: 'flex-start'},
  grip: {paddingHorizontal: 16, paddingVertical: 8, borderRadius: 8,
    backgroundColor: 'rgba(0,0,0,0.85)'},
  menu: {width: 300, flexDirection: 'row', flexWrap: 'wrap', marginTop: 4, padding: 4,
    borderRadius: 8, backgroundColor: 'rgba(0,0,0,0.85)'},
  item: {width: '33.33%', paddingVertical: 10},
  small: {width: '20%', paddingVertical: 10},
  panel: {position: 'absolute', width: 260,
    padding: 10,""", 1),
])

open(X, 'a', encoding='utf-8').write(r"""
// Geser dengan satu jari; kalau jari tidak bergerak dianggap ketukan.
const useDrag = (saved: any, def: any, onSave?: any, onTap?: any) => {
  const [at, setAt] = React.useState(saved ?? def);
  const cur = React.useRef(at);
  const grab = React.useRef<any>(null);
  const place = (p: any) => {
    cur.current = p;
    setAt(p);
  };
  React.useEffect(() => {
    place(saved ?? def);
  }, [saved?.x, saved?.y, def.x, def.y]);
  const touch = (e: any) => {
    const t = e.nativeEvent;
    if (t.type === 'down') {
      if (!grab.current) {
        grab.current = {id: t.id, px: t.px, py: t.py, ...cur.current, moved: false};
      }
      return;
    }
    const g = grab.current;
    if (!g || t.id !== g.id) {
      return;
    }
    const dx = t.px - g.px;
    const dy = t.py - g.py;
    g.moved = g.moved || Math.hypot(dx, dy) > 8;
    if (g.moved) {
      const {width, height} = Dimensions.get('screen');
      place({x: Math.max(0, Math.min(width - 48, g.x + dx)),
        y: Math.max(0, Math.min(height - 48, g.y + dy))});
    }
    if (t.type === 'up') {
      grab.current = null;
      if (g.moved) {
        onSave?.(cur.current);
      } else {
        onTap?.();
      }
    }
  };
  return {at, touch};
};

export const XLIcon = ({saved, offset, onSave, onTap, children}: any) => {
  const def = {x: Dimensions.get('screen').width / 2 + offset, y: 0};
  const {at, touch} = useDrag(saved, def, onSave, onTap);
  return (
    <View style={{position: 'absolute', left: at.x, top: at.y, width: 48, height: 48,
      zIndex: 20, alignItems: 'center', justifyContent: 'center'}}>
      <View pointerEvents="none">{children}</View>
      <TouchArea style={StyleSheet.absoluteFill} onXlTouch={touch} />
    </View>
  );
};

const singles = ['A', 'B', 'X', 'Y', 'LeftShoulder', 'RightShoulder', 'LeftTrigger',
  'RightTrigger', 'LeftThumb', 'RightThumb', 'View', 'Menu', 'Nexus', 'DPadUp',
  'DPadDown', 'DPadLeft', 'DPadRight'];

// Menu editor: satu pegangan kecil yang bisa digeser dan diciutkan.
export const XLToolbar = ({items, onAdd}: any) => {
  const [open, setOpen] = React.useState(true);
  const [adding, setAdding] = React.useState(false);
  const def = {x: Dimensions.get('screen').width / 2 - 150, y: 8};
  const {at, touch} = useDrag(null, def, undefined, () => setOpen(v => !v));
  const cell = (title: string, onPress: any, style: any) => (
    <TouchableOpacity key={title} style={style} onPress={onPress}>
      <Text style={styles.label}>{title}</Text>
    </TouchableOpacity>
  );
  return (
    <View style={[styles.bar, {left: at.x, top: at.y}]}>
      <View style={styles.grip}>
        <Text style={styles.label}>⠿ Menu {open ? '▲' : '▼'}</Text>
        <TouchArea style={StyleSheet.absoluteFill} onXlTouch={touch} />
      </View>
      {open && !adding && (
        <View style={styles.menu}>
          {cell('+ Tombol', () => setAdding(true), styles.item)}
          {items.map((i: any) => cell(i[0], i[1], styles.item))}
        </View>
      )}
      {open && adding && (
        <View style={styles.menu}>
          {singles.map(n => cell(short[n] ?? (n === 'Nexus' ? 'XBOX' : n), () => {
            onAdd(n);
            setAdding(false);
          }, styles.small))}
          {cell('Kembali', () => setAdding(false), styles.item)}
        </View>
      )}
    </View>
  );
};
""")

# posisi jari di layar, dipakai untuk menggeser
patch(TC + 'XLiteTouchView.java', [
    ('        WritableMap data = Arguments.createMap();\n',
     '        WritableMap data = Arguments.createMap();\n'
     '        int[] origin = new int[2];\n'
     '        getLocationOnScreen(origin);\n'
     '        data.putDouble("px", (origin[0] + event.getX(index)) / density);\n'
     '        data.putDouble("py", (origin[1] + event.getY(index)) / density);\n', 1),
])

patch(N, [
    ('XLitePanel} from', 'XLitePanel, XLIcon} from', 1),
    ('const xlBright = xl.xl_bright ?? 0;', 'const xlBright = xl.xl_bright2 ?? 50;', 1),
    ('const xlContrast = xl.xl_contrast ?? 100;', 'const xlContrast = xl.xl_contrast2 ?? 50;', 1),
    ('const xlSat = xl.xl_sat ?? 100;', 'const xlSat = xl.xl_sat2 ?? 50;', 1),
    ('xlSharp > 0 || xlBright !== 0 || xlContrast !== 100 || xlSat !== 100;',
     'xlSharp > 0 || xlBright !== 50 || xlContrast !== 50 || xlSat !== 50;', 1),
    ('xlBrightness: xlBright / 100, xlContrast: xlContrast / 100,',
     'xlBrightness: (xlBright - 50) / 100, xlContrast: 1 + (xlContrast - 50) / 100,', 1),
    ('xlSaturation: xlSat / 100}}', 'xlSaturation: xlSat / 50}}', 1),
])
sub(N, r"<View\s+style=\{\{position: 'absolute', top: 0, left: '50%', marginLeft: -24, zIndex: 20\}\}>\s+<IconButton([\s\S]*?)onPress=\{\(\) => \{\s+(ToastAndroid[\s\S]*?setTouchMode\(!touchMode\);)\s+\}\}\s+/>\s+</View>",
    lambda m: """<XLIcon saved={(settings as any).xl_pos_touch} offset={-72}
          onSave={(p: any) => {
            const next: any = {...settings, xl_pos_touch: p};
            saveSettings(next);
            setSettings(next);
          }}
          onTap={() => {
            %s
          }}>
          <IconButton%s/>
        </XLIcon>""" % (m[2], m[1]))
sub(N, r"<View style=\{\{position: 'absolute', top: 0, left: '50%', marginLeft: 24, zIndex: 20\}\}>\s+(<IconButton icon=\"tune\"[^\n]*)\n\s+onPress=\{\(\) => setXlPanel\(v => !v\)\} />\s+</View>",
    lambda m: """<XLIcon saved={xl.xl_pos_tune} offset={24}
          onSave={(p: any) => changeXl({xl_pos_tune: p})}
          onTap={() => setXlPanel(v => !v)}>
          %s />
        </XLIcon>""" % m[1])

patch(E, [
    ('XLButtonOptions} from', 'XLButtonOptions, XLToolbar} from', 1),
    ('  const handleReset = () => {', """  const handleAdd = (n: string) => {
    const {width, height} = Dimensions.get('window');
    // tombol arah tunggal disimpan sebagai combo satu tombol agar tidak dibuang saat dimuat
    const arrow = n.startsWith('DPad');
    const name = arrow ? 'Combo' : n;
    setButtons([...buttons, {name, id: `${name}#${Date.now()}`,
      ...(arrow ? {combo: [n]} : {}), x: width / 2 - 30, y: height / 2 - 30,
      scale: 1, show: true}]);
    setReloadKey(Date.now());
  };

  const handleReset = () => {""", 1),
])
sub(E, r"<View style=\{styles\.actions\}>[\s\S]*?(?=\{renderButtons\(\)\})",
    """<XLToolbar
          onAdd={handleAdd}
          items={[
            ['Combo', () => setShowCombo(true)],
            [showGrid ? 'Grid: ON' : 'Grid: OFF', () => setShowGrid(!showGrid)],
            [t('Save'), handleSave],
            [t('Reset'), handleReset],
            [t('Cancel'), onCancel],
          ]}
        />

        """)
print('PATCH TAHAP 6 OK')

# ===== Tahap 7: preset Where Winds Meet (wwm.zip), dua skin, tombol busur =====
if not os.path.exists('wwm.zip'):
    raise SystemExit('PATCH GAGAL: wwm.zip belum di-upload ke halaman utama repo')
os.makedirs('android/app/src/main/res/drawable-nodpi', exist_ok=True)
with zipfile.ZipFile('wwm.zip') as z:
    for item in [n for n in z.namelist() if n.endswith('.png')]:
        open('android/app/src/main/res/drawable-nodpi/xlskin_' + item, 'wb').write(z.read(item))

patch(X, [
    ("return SKINS.filter(n => !n.startsWith('dpad_'));", "return SKINS.filter(n => !n.startsWith('dpad_'));", 1),
    ("const skinsFor = (b: any) => {\n", "const skinsFor = (b: any) => {\n  if (b.wwm) {\n    return [];\n  }\n", 1),
    ("return auto && SKINS.includes(auto)", "return !b.wwm && auto && SKINS.includes(auto)", 1),
    ("export const ComboFace = ({button}: any) => {\n",
     "export const ComboFace = ({button, active}: any) => {\n  if (button.wwm) {\n    return <WwmImage button={button} name={active ? 'cancel' : button.wwm} />;\n  }\n", 1),
    ("export const ComboButton = ({button, opacity, onPressIn, onPressOut}: any) => {\n",
     """export const ComboButton = (props: any) => {
  const kind = props.button.wwm;
  const Special: any = kind === 'stick' ? WwmStick : kind === 'dpad' ? WwmDpad
    : kind === 'bow' ? WwmBow : PlainButton;
  if (kind === 'dash') {
    return null; // sudah dihapus, buang juga dari layout lama
  }
  // fungsi tombol preset selalu ikut daftar terbaru, walau layout sudah tersimpan
  const row = WWM.find(x => x[0] === kind);
  const button = row ? {...props.button, combo: row[5], sequence: !!row[6]} : props.button;
  const Shown: any = kind === 'release' ? WwmRelease : Special;
  return <Shown {...props} button={button} />;
};

// Release hanya muncul selama mode panah aktif
let aiming = false;
const watchers = new Set<any>();
const setAiming = (v: boolean) => {
  aiming = v;
  watchers.forEach(f => f(v));
};
const WwmRelease = (props: any) => {
  const [show, setShow] = React.useState(aiming);
  React.useEffect(() => {
    watchers.add(setShow);
    setShow(aiming);
    return () => {
      watchers.delete(setShow);
    };
  }, []);
  return show ? <PlainButton {...props} /> : null;
};

// Satu tombol gamepad bisa ditahan beberapa tombol layar sekaligus (mis. LT saat membidik).
const holds: any = {};
const hold = (n: string, send: any) => {
  holds[n] = (holds[n] ?? 0) + 1;
  if (holds[n] === 1) {
    send(n);
  }
};
const unhold = (n: string, send: any) => {
  holds[n] = Math.max(0, (holds[n] ?? 0) - 1);
  if (holds[n] === 0) {
    send(n);
  }
};

const PlainButton = ({button, opacity, onPressIn, onPressOut}: any) => {
""", 1),
    ("run.current.pressed.forEach((n: string) => onPressOut(n));",
     "run.current.pressed.forEach((n: string) => unhold(n, onPressOut));", 1),
    ("run.current.pressed.push(n);\n    onPressIn(n);", "run.current.pressed.push(n);\n    hold(n, onPressIn);", 1),
    ("onChange, onClose}: any) => {\n  const screen", "onChange, onClose, onPreset, presetOn}: any) => {\n  const screen", 1),
    ("    <ScrollView>\n      {rows.map(", """    <ScrollView>
      <TouchableOpacity style={styles.btn} onPress={onPreset}>
        <Text style={styles.label}>Preset Where Winds Meet: {presetOn ? 'NYALA' : 'MATI'}</Text>
      </TouchableOpacity>
      <TouchableOpacity style={styles.btn}
        onPress={() => onChange({xl_wwm_skin: settings.xl_wwm_skin === 2 ? 1 : 2})}>
        <Text style={styles.label}>
          Skin preset: {settings.xl_wwm_skin === 2 ? 'TERANG' : 'GELAP'}
        </Text>
      </TouchableOpacity>
      {rows.map(""", 1),
])

open(X, 'a', encoding='utf-8').write(r"""
// nama, x, y, lebar, tinggi (piksel pada gambar 2912x1344), tombol, berurutan
const WWM: any[] = [
  ['pause', 192, 185, 165, 172, ['Menu']], ['select', 422, 185, 165, 172, ['View']],
  ['stick', 185, 828, 366, 366, []], ['dpad', 343, 477, 276, 275, []],
  ['wind', 635, 364, 166, 169, ['RightThumb']], ['crouch', 617, 784, 165, 169, ['LeftThumb']],
  ['walk', 878, 886, 171, 170, ['LeftTrigger', 'LeftThumb'], true],
  ['light', 2170, 721, 180, 192, ['X']], ['charged', 2340, 490, 188, 126, ['Y']],
  ['deflect', 2200, 528, 125, 125, ['RightShoulder']],
  ['block', 1712, 815, 168, 170, ['LeftShoulder']],
  ['jump', 2371, 631, 126, 299, ['B']], ['fly', 2061, 923, 304, 125, ['A']],
  ['lightness', 2016, 601, 182, 131, ['A']],
  ['mskill', 817, 582, 166, 175, ['RightTrigger']],
  ['ma', 1076, 582, 167, 175, ['RightTrigger', 'A'], true],
  ['my', 1288, 581, 168, 176, ['RightTrigger', 'Y'], true],
  ['mb', 1501, 582, 167, 175, ['RightTrigger', 'B'], true],
  ['mx', 1713, 582, 168, 175, ['RightTrigger', 'X'], true],
  ['interact', 1575, 330, 167, 170, ['RightTrigger']], ['execute', 1870, 402, 167, 170, ['Y', 'B']],
  ['release', 2069, 257, 186, 189, ['RightTrigger']], ['bow', 2368, 270, 124, 124, []],
  ['buff', 1922, 924, 125, 126, ['RightTrigger', 'DPadRight'], true],
  ['lock', 2384, 942, 92, 89, ['RightThumb']],
  ['martial', 1456, 821, 201, 169, ['LeftTrigger']],
];

export const wwmLayout = (): any[] => {
  const {width, height} = Dimensions.get('screen');
  const k = width / 2912;
  return [
    ...WWM.map(([wwm, x, y, w, h, combo, sequence]) => ({name: 'Combo', id: 'wwm_' + wwm,
      wwm, combo, sequence: !!sequence, x: Math.round(x * k),
      y: Math.round((y * height) / 1344), w: Math.round(w * k), h: Math.round(h * k),
      scale: 1, show: true})),
    // disembunyikan, supaya D-pad dan tombol makro bawaan tidak ditambahkan lagi
    {...createDefaultVirtualDPadButton(0, 0, 160, 160), show: false, stub: true},
    {...createDefaultMacroLayoutButton(width, height), show: false, stub: true},
  ];
};

const sizeOf = (b: any) => ({width: b.w * (b.scale ?? 1), height: b.h * (b.scale ?? 1)});

const WwmImage = ({button, name}: any) => (
  <Image source={{uri: `xlskin_wwm${(getSettings() as any).xl_wwm_skin === 2 ? 2 : 1}_${name}`}}
    style={sizeOf(button)} />
);

// area sentuh persis seukuran gambar
const Box = ({button, opacity, onTouch, children}: any) => (
  <View style={[{position: 'absolute', zIndex: 10, left: button.x, top: button.y, opacity},
    sizeOf(button)]}>
    {children}
    <TouchArea style={StyleSheet.absoluteFill} onXlTouch={onTouch} />
  </View>
);

const useFinger = (onPoint: any, onEnd: any) => {
  const finger = React.useRef<any>(null);
  React.useEffect(() => () => onEnd(), []);
  return (e: any) => {
    const t = e.nativeEvent;
    if (t.type === 'down' && finger.current === null) {
      finger.current = t.id;
    }
    if (t.id !== finger.current) {
      return;
    }
    if (t.type === 'up') {
      finger.current = null;
      onEnd();
    } else {
      onPoint(t);
    }
  };
};

const WwmStick = ({button, opacity, onStickMove}: any) => {
  const {width, height} = sizeOf(button);
  const [dot, setDot] = React.useState<any>(null);
  const touch = useFinger((t: any) => {
    let x = (t.x - width / 2) / (width * 0.35);
    let y = (t.y - height / 2) / (height * 0.35);
    const d = Math.max(1, Math.hypot(x, y));
    x /= d;
    y /= d;
    setDot({x, y});
    onStickMove('left', {x, y});
  }, () => {
    setDot(null);
    onStickMove('left', {x: 0, y: 0});
  });
  return (
    <Box button={button} opacity={opacity} onTouch={touch}>
      <WwmImage button={button} name="stick" />
      {dot && <View style={{position: 'absolute', width: width * 0.3, height: width * 0.3,
        borderRadius: width, backgroundColor: 'rgba(255,255,255,0.8)',
        left: width * (0.35 + dot.x * 0.35), top: height * (0.35 + dot.y * 0.35)}} />}
    </Box>
  );
};

const WwmDpad = ({button, opacity, onPressIn, onPressOut}: any) => {
  const {width, height} = sizeOf(button);
  const now = React.useRef<any>(null);
  const set = (n: any) => {
    if (n === now.current) {
      return;
    }
    if (now.current) {
      unhold(now.current, onPressOut);
    }
    now.current = n;
    if (n) {
      hold(n, onPressIn);
    }
  };
  const touch = useFinger((t: any) => {
    const x = t.x - width / 2;
    const y = t.y - height / 2;
    set(Math.hypot(x, y) < width * 0.1 ? null
      : Math.abs(x) > Math.abs(y) ? (x > 0 ? 'DPadRight' : 'DPadLeft')
        : y > 0 ? 'DPadDown' : 'DPadUp');
  }, () => set(null));
  return (
    <Box button={button} opacity={opacity} onTouch={touch}>
      <WwmImage button={button} name="dpad" />
    </Box>
  );
};

// Ketuk: LT+RT sebentar lalu LT tetap ditahan. Ketuk lagi: LT dilepas.
const WwmBow = ({button, opacity, onPressIn, onPressOut}: any) => {
  const [aim, setAim] = React.useState(false);
  const s = React.useRef<any>({lt: false, rt: false, timers: []});
  const rt = (on: boolean) => {
    if (on !== s.current.rt) {
      s.current.rt = on;
      on ? hold('RightTrigger', onPressIn) : unhold('RightTrigger', onPressOut);
    }
  };
  const stop = () => {
    s.current.timers.forEach(clearTimeout);
    rt(false);
    if (s.current.lt) {
      s.current.lt = false;
      unhold('LeftTrigger', onPressOut);
    }
  };
  const touch = useFinger(() => {}, () => {});
  React.useEffect(() => () => {
    stop();
    setAiming(false);
  }, []);
  const onTouch = (e: any) => {
    if (e.nativeEvent.type === 'down') {
      if (s.current.lt) {
        stop();
        setAim(false);
        setAiming(false);
      } else {
        s.current.lt = true;
        hold('LeftTrigger', onPressIn);
        s.current.timers = [setTimeout(() => rt(true), 80), setTimeout(() => rt(false), 260)];
        setAim(true);
        setAiming(true);
      }
    }
    touch(e);
  };
  return (
    <Box button={button} opacity={opacity} onTouch={onTouch}>
      <ComboFace button={button} active={aim} />
    </Box>
  );
};

import {createDefaultVirtualDPadButton} from '../utils/virtualDPad';
import {createDefaultMacroLayoutButton} from '../utils/virtualMacro';
""")

patch(G, [('onPressIn={handlePressIn} onPressOut={handlePressOut} />',
           'onPressIn={handlePressIn} onPressOut={handlePressOut}\n              onStickMove={handleStickMove} />', 1)])
patch(E, [
    ('XLToolbar} from', 'XLToolbar, wwmLayout} from', 1),
    ('{buttons.map(button => {\n', '{buttons.map(button => {\n        if ((button as any).stub || (button as any).wwm === "dash") {\n          return null;\n        }\n', 1),
    ('setButtons(defaultButtons.map(button => ({...button})));\n    setReloadKey',
     "setButtons(profileName === 'WWM' ? wwmLayout()\n      : defaultButtons.map(button => ({...button})));\n    setReloadKey", 1),
])
patch(N, [
    ('XLitePanel, XLIcon} from', 'XLitePanel, XLIcon, wwmLayout} from', 1),
    ("import {saveSettings as saveGamepadLayout} from '../store/gamepadStore';",
     "import {saveSettings as saveGamepadLayout, getSettings as getLayouts} from '../store/gamepadStore';", 1),
    ('  const renderVirtualGamepad = () => {', """  const toggleWwm = () => {
    const on = xl.custom_virtual_gamepad === 'WWM';
    if (!on && !getLayouts().WWM) {
      saveGamepadLayout('WWM', wwmLayout());
    }
    // layout sebelumnya diingat dan tidak diubah
    changeXl(on ? {custom_virtual_gamepad: xl.xl_prev ?? ''}
      : {custom_virtual_gamepad: 'WWM', xl_prev: xl.custom_virtual_gamepad ?? ''});
    setGamepadLayoutVersion(prev => prev + 1);
    setShowVirtualGamepad(true);
  };

  const renderVirtualGamepad = () => {""", 1),
    ("const style = xl.xl_outline !== false ? 'garis' : 'penuh';",
     "const style = `${xl.xl_outline !== false}-${xl.xl_wwm_skin ?? 1}`;", 1),
    ('onClose={() => setXlPanel(false)} />',
     "onClose={() => setXlPanel(false)}\n          onPreset={toggleWwm} presetOn={xl.custom_virtual_gamepad === 'WWM'} />", 1),
])
print('PATCH TAHAP 7 OK')

# ===== Tahap 8: ikon dikunci, rasio di mode sentuh, layar lebar, kamera saat tombol ditahan =====
S = 'src/common/streamDimensions.ts'
O = 'src/components/NativeTouchOverlay.tsx'

patch(X, [
    ("['lightness', 2016, 601, 182, 131, ['A']],", "", 1),
    ("if (kind === 'dash') {", "if (kind === 'dash' || kind === 'lightness') {", 1),
    # ikon hanya bisa dipindah lewat tombol Pindahkan
    ("const useDrag = (saved: any, def: any, onSave?: any, onTap?: any) => {",
     "const useDrag = (saved: any, def: any, onSave?: any, onTap?: any,\n  movable = true, onHold?: any) => {", 1),
    ("grab.current = {id: t.id, px: t.px, py: t.py, ...cur.current, moved: false};",
     """grab.current = {id: t.id, px: t.px, py: t.py, ...cur.current, moved: false};
        const mine: any = grab.current;
        if (!movable && onHold) {
          mine.timer = setTimeout(() => {
            mine.held = true;
            onHold();
          }, 500);
        }""", 1),
    ("g.moved = g.moved || Math.hypot(dx, dy) > 8;",
     "g.moved = g.moved || (movable && Math.hypot(dx, dy) > 8);", 1),
    ("""      grab.current = null;
      if (g.moved) {
        onSave?.(cur.current);
      } else {""", """      grab.current = null;
      clearTimeout(g.timer);
      if (g.moved) {
        onSave?.(cur.current);
      } else if (!g.held) {""", 1),
    ("requireNativeComponent, Dimensions} from", "requireNativeComponent, Dimensions} from", 1),
    ("      {rows.map(", """      <TouchableOpacity style={styles.btn}
        onPress={() => onChange({xl_wide: !settings.xl_wide})}>
        <Text style={styles.label}>
          Layar lebar (eksperimen): {settings.xl_wide ? 'NYALA' : 'MATI'}
        </Text>
        <Text style={styles.label}>berlaku setelah masuk game lagi</Text>
      </TouchableOpacity>
      {rows.map(""", 1),
])
sub(X, r"export const XLIcon = [\s\S]*?\n};\n", lambda m: """export const XLIcon = ({saved, offset, onSave, onTap, children}: any) => {
  const screen = Dimensions.get('screen');
  const def = {x: screen.width / 2 + offset, y: 0};
  // 0 = biasa, 1 = tawaran Pindahkan, 2 = sedang dipindah
  const [mode, setMode] = React.useState(0);
  React.useEffect(() => {
    if (mode !== 1) {
      return;
    }
    const timer = setTimeout(() => setMode(0), 4000);
    return () => clearTimeout(timer);
  }, [mode]);
  const {at, touch} = useDrag(saved, def,
    (p: any) => {
      setMode(0);
      onSave(p);
    },
    () => (mode === 0 ? onTap() : setMode(0)),
    mode === 2, () => setMode(1));
  const above = at.y > screen.height / 2;
  return (
    <View pointerEvents="box-none" style={{position: 'absolute', left: at.x - 36,
      top: above ? at.y - 40 : at.y, width: 120, height: 88, zIndex: 20}}>
      <View style={{position: 'absolute', left: 36, top: above ? 40 : 0, width: 48,
        height: 48, alignItems: 'center', justifyContent: 'center', borderRadius: 24,
        borderWidth: mode === 2 ? 2 : 0, borderColor: '#fff'}}>
        <View pointerEvents="none">{children}</View>
        <TouchArea style={StyleSheet.absoluteFill} onXlTouch={touch} />
      </View>
      {mode > 0 && (
        <TouchableOpacity style={[styles.grip, {position: 'absolute', left: 0, width: 120,
          top: above ? 0 : 50}]} onPress={() => setMode(2)}>
          <Text style={styles.label}>{mode === 1 ? 'Pindahkan' : 'Geser ikon'}</Text>
        </TouchableOpacity>
      )}
    </View>
  );
};
""")
patch(E, [('wwm === "dash") {', 'wwm === "dash" || (button as any).wwm === "lightness") {', 1)])

patch(S, [
    ('export function streamDimensions(', """import {Dimensions} from 'react-native';
import {getSettings} from '../store/settingStore';

// rasio gambar yang benar-benar diterima, dipakai untuk memetakan sentuhan
export const xlVideo = {aspect: 16 / 9};

export function streamDimensions(""", 1),
    ('const width = (height * 16) / 9;', """const screen = Dimensions.get('screen');
  const aspect = (getSettings() as any).xl_wide
    ? Math.max(screen.width, screen.height) / Math.min(screen.width, screen.height)
    : 16 / 9;
  const width = Math.round((height * aspect) / 2) * 2;""", 1),
])

patch(O, [
    ("import {TouchArea} from './XLite';", "import {TouchArea} from './XLite';\nimport {xlVideo} from '../common/streamDimensions';", 1),
    ("const STREAM_ASPECT_RATIO = 16 / 9;\n", "", 1),
    ("      const pointerId = Math.max(0, Math.floor(Number(touch.identifier ?? 0)));\n      const localX",
     "      const videoRect = resolveVideoRect(layout.width, layout.height, videoFormat);\n"
     "      const pointerId = Math.max(0, Math.floor(Number(touch.identifier ?? 0)));\n      const localX", 1),
    ("[enabled, onPointerInput, videoRect],", "[enabled, onPointerInput, layout, videoFormat],", 1),
])
sub(O, r"  const videoRect = React\.useMemo\([\s\S]*?\);\n\n", lambda m: '')
sub(O, r"  if \(videoFormat === 'Zoom'\) \{[\s\S]*?\n};\n", lambda m: """  if (videoFormat === 'Stretch') {
    return {x: 0, y: 0, width, height};
  }
  const [w, h] = (videoFormat || '').split(':').map(Number);
  const target = w > 0 && h > 0 ? w / h : xlVideo.aspect;
  // Zoom memenuhi layar (terpotong), selain itu pas di dalam layar
  const byHeight = (width / height > target) !== (videoFormat === 'Zoom');
  const fw = byHeight ? height * target : width;
  const fh = byHeight ? height : width / target;
  return {x: (width - fw) / 2, y: (height - fh) / 2, width: fw, height: fh};
};
""")

patch(N, [
    ("const video_format = touchMode ? '' : settings.video_format;", """const video_format = settings.video_format;

  React.useEffect(() => {
    const read = () => {
      webrtcClient?.getStreamState?.().then((res: any) => {
        const size = /(\\d{3,})\\D+(\\d{3,})/.exec(res?.resolution || '');
        if (!size) {
          return;
        }
        xlVideo.aspect = Number(size[1]) / Number(size[2]);
        const input: any = webrtcClient.getChannelProcessor('input');
        if (input) {
          input._serverWidth = Number(size[1]);
          input._serverHeight = Number(size[2]);
        }
      }).catch(() => {});
    };
    if (!touchMode || !(settings as any).xl_wide) {
      xlVideo.aspect = 16 / 9;
      return;
    }
    read();
    const timer = setInterval(read, 5000);
    return () => clearInterval(timer);
  }, [touchMode, webrtcClient, (settings as any).xl_wide]);""", 1),
    ('  const walking = React.useRef(false);\n',
     '  const walking = React.useRef(false);\n  const xlHeld = React.useRef(new Set<string>());\n', 1),
    ('<LookGate walking={walking}',
     '<LookGate walking={{get current() {\n          return walking.current || xlHeld.current.size > 0;\n        }}}', 1),
    ("wwmLayout} from '../components/XLite';",
     "wwmLayout} from '../components/XLite';\nimport {xlVideo} from '../common/streamDimensions';", 1),
])
for fn, verb in (('handleButtonPressIn', 'add'), ('handleButtonPressOut', 'delete')):
    sub(N, r"(const %s = name => \{\n\s+const names = Array\.isArray\(name\) \? name : \[name\];\n)" % fn,
        lambda m: m[1] + "    names.forEach(n => xlHeld.current.%s(n));\n" % verb)
print('PATCH TAHAP 8 OK')

# ===== Tahap 9: panel baru, titik default di slider, tombol sembunyikan, halaman setting =====
os.makedirs('android/app/src/main/assets/fonts', exist_ok=True)
with zipfile.ZipFile('wwm.zip') as z:
    for f in ('xl_regular.ttf', 'xl_medium.ttf'):
        open('android/app/src/main/assets/fonts/' + f, 'wb').write(z.read('fonts/' + f))

sub(X, r"export const XLitePanel = [\s\S]*?\n};\n", lambda m: """// Slider sendiri: ada titik di posisi default dan nilainya "menempel" di situ
const XLSlider = ({title, min, max, def, value, unit = '', onDone}: any) => {
  const [v, setV] = React.useState(value);
  const width = React.useRef(1);
  const last = React.useRef(value);
  React.useEffect(() => {
    setV(value);
    last.current = value;
  }, [value]);
  const touch = (e: any) => {
    const t = e.nativeEvent;
    let next = min + Math.max(0, Math.min(1, t.x / width.current)) * (max - min);
    if (def !== undefined && Math.abs(next - def) <= (max - min) * 0.05) {
      next = def;
    }
    next = Math.round(next);
    if (next !== last.current) {
      if (next === def) {
        Vibration.vibrate(20);
      }
      last.current = next;
      setV(next);
    }
    if (t.type === 'up') {
      onDone(next);
    }
  };
  const at = (x: number) => `${((x - min) / (max - min)) * 100}%`;
  return (
    <View style={ui.block}>
      <View style={ui.line}>
        <Text style={ui.text}>{title}</Text>
        <Text style={ui.value}>{v}{unit}</Text>
      </View>
      <View style={ui.slider} onLayout={e => (width.current = e.nativeEvent.layout.width)}>
        <View style={ui.track} />
        <View style={[ui.track, ui.fill, {width: at(v) as any}]} />
        {def !== undefined && <View style={[ui.dot, {left: at(def) as any}]} />}
        <View style={[ui.thumb, {left: at(v) as any}]} />
        <TouchArea style={StyleSheet.absoluteFill} onXlTouch={touch} />
      </View>
    </View>
  );
};

const XLRow = ({title, value, on, onPress}: any) => (
  <TouchableOpacity style={[ui.line, ui.row]} onPress={onPress}>
    <Text style={ui.text}>{title}</Text>
    <Text style={[ui.chip, on && ui.chipOn]}>{value}</Text>
  </TouchableOpacity>
);

export const XLitePanel = ({settings, onChange, onClose, onPreset, presetOn,
  touchOn, onTouch}: any) => {
  const screen = Dimensions.get('screen');
  const drag = useDrag(settings.xl_pos_panel, {x: screen.width - 300, y: 20},
    (p: any) => onChange({xl_pos_panel: p}));
  const opacity = Math.round((settings.virtual_gamepad_opacity ?? 0.7) * 100);
  const onOff = (v: boolean) => (v ? 'Nyala' : 'Mati');
  return (
    <View style={[ui.panel, {left: drag.at.x, top: drag.at.y, height: screen.height * 0.88}]}>
      <View style={[ui.line, ui.header]}>
        <View style={ui.grow}>
          <Text style={ui.title}>⠿  Pengaturan</Text>
          <TouchArea style={StyleSheet.absoluteFill} onXlTouch={drag.touch} />
        </View>
        <TouchableOpacity onPress={onClose} style={ui.close}>
          <Text style={ui.title}>✕</Text>
        </TouchableOpacity>
      </View>
      <ScrollView showsVerticalScrollIndicator={false}>
        <Text style={ui.section}>GAMBAR</Text>
        {rows.slice(0, 4).map(([key, title, min, max, def]) => (
          <XLSlider key={key} title={title} min={min} max={max} def={def}
            value={settings[key] ?? def} onDone={(v: number) => onChange({[key]: v})} />
        ))}
        <XLRow title="Layar lebar (masuk ulang)" value={onOff(!!settings.xl_wide)}
          on={!!settings.xl_wide} onPress={() => onChange({xl_wide: !settings.xl_wide})} />
        <Text style={ui.section}>KONTROL</Text>
        <XLRow title="Sentuhan native" value={onOff(touchOn)} on={touchOn} onPress={onTouch} />
        <XLRow title="Geser layar = kamera" value={onOff(settings.xl_look !== false)}
          on={settings.xl_look !== false}
          onPress={() => onChange({xl_look: settings.xl_look === false})} />
        <XLSlider title="Sensitivitas kamera" min={1} max={6} def={2}
          value={settings.xl_sens ?? 2} onDone={(v: number) => onChange({xl_sens: v})} />
        <Text style={ui.section}>TOMBOL</Text>
        <XLRow title="Preset Where Winds Meet" value={onOff(presetOn)} on={presetOn}
          onPress={onPreset} />
        <XLRow title="Skin preset" value={settings.xl_wwm_skin === 2 ? 'Terang' : 'Gelap'}
          onPress={() => onChange({xl_wwm_skin: settings.xl_wwm_skin === 2 ? 1 : 2})} />
        <XLRow title="Tampilan tombol" value={settings.xl_outline === false ? 'Penuh' : 'Garis'}
          onPress={() => onChange({xl_outline: settings.xl_outline === false})} />
        <XLSlider title="Opasitas" min={5} max={100} def={70} unit="%" value={opacity}
          onDone={(v: number) => onChange({virtual_gamepad_opacity: v / 100})} />
        <XLRow title="Gambar & kamera" value="Reset" onPress={() => {
          const next: any = {};
          rows.forEach(r => (next[r[0]] = r[4]));
          onChange(next);
        }} />
        <XLRow title="Posisi ikon & panel" value="Reset" onPress={() =>
          onChange({xl_pos_eye: null, xl_pos_tune: null, xl_pos_panel: null})} />
      </ScrollView>
    </View>
  );
};

const font = {fontFamily: 'xl_regular', color: '#fff', includeFontPadding: false};
const ui = StyleSheet.create({
  panel: {position: 'absolute', width: 280, paddingHorizontal: 16, paddingBottom: 8,
    borderRadius: 18, backgroundColor: 'rgba(16,18,22,0.92)', zIndex: 30},
  line: {flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between'},
  header: {paddingVertical: 10},
  grow: {flex: 1, paddingVertical: 4},
  close: {paddingHorizontal: 8, paddingVertical: 4},
  title: {...font, fontFamily: 'xl_medium', fontSize: 15},
  section: {...font, fontFamily: 'xl_medium', fontSize: 10, letterSpacing: 1.5,
    color: '#7fd1c7', marginTop: 10, marginBottom: 2},
  block: {paddingTop: 6},
  row: {paddingVertical: 8},
  text: {...font, fontSize: 12.5, flexShrink: 1},
  value: {...font, fontSize: 12, color: '#aab'},
  chip: {...font, fontSize: 11, paddingHorizontal: 10, paddingVertical: 3, borderRadius: 10,
    overflow: 'hidden', backgroundColor: 'rgba(255,255,255,0.12)'},
  chipOn: {backgroundColor: '#2e8b7f'},
  slider: {height: 28, justifyContent: 'center', marginHorizontal: 8},
  track: {position: 'absolute', left: 0, right: 0, height: 3, borderRadius: 2,
    backgroundColor: 'rgba(255,255,255,0.18)'},
  fill: {right: undefined, backgroundColor: '#7fd1c7'},
  dot: {position: 'absolute', width: 8, height: 8, marginLeft: -4, borderRadius: 4,
    backgroundColor: '#fff'},
  thumb: {position: 'absolute', width: 16, height: 16, marginLeft: -8, borderRadius: 8,
    backgroundColor: '#7fd1c7'},
});
""")
patch(X, [('requireNativeComponent, Dimensions} from', 'requireNativeComponent, Dimensions, Vibration} from', 1)])
patch(TC + 'XLiteTouchView.java', [
    ('        WritableMap data = Arguments.createMap();\n',
     '        if (getParent() != null) {\n'
     '            getParent().requestDisallowInterceptTouchEvent(true);\n'
     '        }\n'
     '        WritableMap data = Arguments.createMap();\n', 1),
])

# tombol sentuh diganti tombol mata (sembunyikan semua tombol)
sub(N, r"<XLIcon saved=\{\(settings as any\)\.xl_pos_touch\}[\s\S]*?</XLIcon>",
    lambda m: """<XLIcon saved={xl.xl_pos_eye} offset={-72}
          onSave={(p: any) => changeXl({xl_pos_eye: p})}
          onTap={() => {
            xlHeld.current.clear();
            walking.current = false;
            setXlHidden(v => !v);
          }}>
          <IconButton icon={xlHidden ? 'eye-off' : 'eye'} iconColor="#fff" size={24}
            style={{opacity: 0.45}} />
        </XLIcon>""")
patch(N, [
    ('  const walking = React.useRef(false);\n',
     '  const walking = React.useRef(false);\n  const [xlHidden, setXlHidden] = React.useState(false);\n', 1),
    ("    const useCustomVirtualGamepad = settings.custom_virtual_gamepad !== '';\n",
     "    if (xlHidden) {\n      return <View style={StyleSheet.absoluteFill}>{background}</View>;\n    }\n"
     "    const useCustomVirtualGamepad = settings.custom_virtual_gamepad !== '';\n", 1),
    ("presetOn={xl.custom_virtual_gamepad === 'WWM'} />",
     """presetOn={xl.custom_virtual_gamepad === 'WWM'} touchOn={touchMode}
          onTouch={() => setTouchMode(!touchMode)} />""", 1),
])

# halaman setting aplikasi: kartu ringkas dan font yang sama
I = 'src/components/SettingItem.tsx'
sub(I, r"titleStyle=\{\s+isFocused\s+\? \{color: theme\.colors\.primary, fontWeight: '700'\}\s+: undefined\s+\}",
    lambda m: """titleStyle={[
            {fontFamily: 'xl_medium', fontSize: 15},
            isFocused && {color: theme.colors.primary},
          ]}
          descriptionStyle={{fontFamily: 'xl_regular', fontSize: 12, opacity: 0.7}}""")
sub(I, r"\{!isFocused && <Divider />\}", lambda m: '')
patch(I, [('    marginHorizontal: 8,\n    marginVertical: 2,\n    borderRadius: 10,\n',
           "    marginHorizontal: 12,\n    marginVertical: 4,\n    borderRadius: 14,\n    backgroundColor: 'rgba(127,127,127,0.10)',\n", 1)])
patch('src/pages/Settings.tsx', [
    ('    minHeight: 112,\n    borderRadius: 18,\n', '    minHeight: 84,\n    borderRadius: 14,\n', 1),
    ("  cardTitle: {\n    fontWeight: '700',\n    marginBottom: 5,\n",
     "  cardTitle: {\n    fontFamily: 'xl_medium',\n    marginBottom: 2,\n", 1),
    ('  cardSummary: {\n    lineHeight: 19,\n', "  cardSummary: {\n    fontFamily: 'xl_regular',\n    lineHeight: 18,\n    opacity: 0.7,\n", 1),
])
print('PATCH TAHAP 9 OK')

# ===== Tahap 10: sentuhan di tepi layar, rasio aspek di dalam game, kontras lebih kuat =====
patch(X, [('        <Text style={ui.section}>KONTROL</Text>\n', """        <XLRow title="Rasio aspek"
          value={ASPECTS[Math.max(0, ASPECTS.findIndex(a => a[0] === (settings.video_format || '')))][1]}
          onPress={() => {
            const i = ASPECTS.findIndex(a => a[0] === (settings.video_format || ''));
            onChange({video_format: ASPECTS[(i + 1) % ASPECTS.length][0]});
          }} />
        <Text style={ui.section}>KONTROL</Text>
""", 1),
    ('const font = {', """const ASPECTS = [['', 'Asli'], ['Stretch', 'Stretch'], ['Zoom', 'Zoom'], ['16:10', '16:10'],
  ['18:9', '18:9'], ['20:9', '20:9'], ['21:9', '21:9'], ['4:3', '4:3']];
const font = {""", 1),
])
# sentuhan di luar perkiraan area video dijepit ke tepi, bukan dibuang
patch(O, [("      if (type === 'pointerdown' && !isInside) {\n        return null;\n      }\n", '', 1)])
patch(N, [
    # ukuran video dibaca di mode sentuh apa pun, dicoba cepat sampai dapat
    ("""    if (!touchMode || !(settings as any).xl_wide) {
      xlVideo.aspect = 16 / 9;
      return;
    }
    read();
    const timer = setInterval(read, 5000);
    return () => clearInterval(timer);""", """    if (!touchMode) {
      return;
    }
    read();
    let count = 0;
    const timer = setInterval(() => {
      count += 1;
      if (count <= 10 || count % 10 === 0) {
        read();
      }
    }, 1000);
    return () => clearInterval(timer);""", 1),
    # 50 = normal; ke atas sampai 2x, ke bawah sampai 0,5x
    ('xlContrast: 1 + (xlContrast - 50) / 100,',
     'xlContrast: 1 + (xlContrast - 50) / (xlContrast > 50 ? 50 : 100),', 1),
])
print('PATCH TAHAP 10 OK')

# ===== Tahap 11: peringatan waktu hanya di 2 menit terakhir, tanpa getaran =====
sub(N, r"          if \(\n            remaining <= 5 \* 60 &&[\s\S]*?triggerPlaytimeReminder\(60\);\n          \}\n",
    lambda m: """          if (
            remaining <= 2 * 60 &&
            remaining > 0 &&
            !hasReminded5MinRef.current
          ) {
            hasReminded5MinRef.current = true;
            triggerPlaytimeReminder(2);
          }
""")
sub(N, r"      try \{\n        Vibration\.vibrate\(\[0, 250, 150, 250\]\);\n      \} catch \{\}\n      try \{\n        GamepadManager\.vibrate\([\s\S]*?\} catch \{\}\n",
    lambda m: '')
print('PATCH TAHAP 11 OK')

# ===== Tahap 12: perbaikan posisi sentuh, Bicubic, Deblock/Deband, gaya SGSR 1 =====
# ukuran ruang sentuh ditentukan server (ServerMetadata), jangan ditimpa ukuran video
patch(N, [("""        const input: any = webrtcClient.getChannelProcessor('input');
        if (input) {
          input._serverWidth = Number(size[1]);
          input._serverHeight = Number(size[2]);
        }
""", '', 1)])

patch(S.replace(S, 'android/app/src/main/assets/fsr/2.0/adaptive_sharpen_fragment.glsl'), [
    ('void xlBase() {', """uniform float xlUp;
uniform float xlDeblock;

vec3 bicubic(vec2 uv, vec2 t) {
    vec2 p = uv / t;
    vec2 c = floor(p - 0.5) + 0.5;
    vec2 f = p - c;
    vec2 w0 = f * (-0.5 + f * (1.0 - 0.5 * f));
    vec2 w1 = 1.0 + f * f * (-2.5 + 1.5 * f);
    vec2 w2 = f * (0.5 + f * (2.0 - 1.5 * f));
    vec2 w3 = f * f * (-0.5 + 0.5 * f);
    vec2 w12 = w1 + w2;
    vec2 a = (c - 1.0) * t;
    vec2 m = (c + w2 / w12) * t;
    vec2 b = (c + 2.0) * t;
    vec3 sum =
        sampleInput(vec2(a.x, a.y)) * w0.x * w0.y + sampleInput(vec2(m.x, a.y)) * w12.x * w0.y +
        sampleInput(vec2(b.x, a.y)) * w3.x * w0.y + sampleInput(vec2(a.x, m.y)) * w0.x * w12.y +
        sampleInput(vec2(m.x, m.y)) * w12.x * w12.y + sampleInput(vec2(b.x, m.y)) * w3.x * w12.y +
        sampleInput(vec2(a.x, b.y)) * w0.x * w3.y + sampleInput(vec2(m.x, b.y)) * w12.x * w3.y +
        sampleInput(vec2(b.x, b.y)) * w3.x * w3.y;
    return clamp(sum, 0.0, 1.0);
}

// Snapdragon Game Super Resolution 1 (sgsr1_shader_mobile.frag, mode RGBA)
// Copyright (c) 2025, Qualcomm Innovation Center, Inc. All rights reserved.
// SPDX-License-Identifier: BSD-3-Clause
// Disesuaikan: textureGather (ES 3.1) diganti 4 pembacaan, input video Android.
#define EdgeThreshold 8.0/255.0
#define EdgeSharpness 2.0

float fastLanczos2(float x) {
    float wA = x - 4.0;
    float wB = x * wA - wA;
    wA *= wA;
    return wB * wA;
}

vec2 weightY(float dx, float dy, float c, float std) {
    float x = ((dx * dx) + (dy * dy)) * 0.55 + clamp(abs(c) * std, 0.0, 1.0);
    float w = fastLanczos2(x);
    return vec2(w, w * c);
}

// urutan hasil sama dengan textureGather: x=(0,1) y=(1,1) z=(1,0) w=(0,0)
vec4 gatherG(vec2 uv, vec2 t) {
    vec2 o = (floor(uv / t - 0.5) + 0.5) * t;
    return vec4(sampleInput(o + vec2(0.0, t.y)).g, sampleInput(o + t).g,
                sampleInput(o + vec2(t.x, 0.0)).g, sampleInput(o).g);
}

vec3 sgsr(vec2 uv, vec2 t) {
    vec4 color;
    color.xyz = sampleInput(uv);

    vec2 imgCoord = (uv / t) + vec2(-0.5, 0.5);
    vec2 imgCoordPixel = floor(imgCoord);
    vec2 coord = imgCoordPixel * t;
    vec2 pl = imgCoord - imgCoordPixel;
    vec4 left = gatherG(coord, t);

    float edgeVote = abs(left.z - left.y) + abs(color.y - left.y) + abs(color.y - left.z);
    if (edgeVote > EdgeThreshold) {
        coord.x += t.x;

        vec4 right = gatherG(coord + vec2(t.x, 0.0), t);
        vec4 upDown;
        upDown.xy = gatherG(coord + vec2(0.0, -t.y), t).wz;
        upDown.zw = gatherG(coord + vec2(0.0, t.y), t).yx;

        float mean = (left.y + left.z + right.x + right.w) * 0.25;
        left = left - vec4(mean);
        right = right - vec4(mean);
        upDown = upDown - vec4(mean);
        color.w = color.y - mean;

        float sum = (((((abs(left.x) + abs(left.y)) + abs(left.z)) + abs(left.w)) +
            (((abs(right.x) + abs(right.y)) + abs(right.z)) + abs(right.w))) +
            (((abs(upDown.x) + abs(upDown.y)) + abs(upDown.z)) + abs(upDown.w)));
        float std = 2.181818 / sum;

        vec2 aWY = weightY(pl.x, pl.y + 1.0, upDown.x, std);
        aWY += weightY(pl.x - 1.0, pl.y + 1.0, upDown.y, std);
        aWY += weightY(pl.x - 1.0, pl.y - 2.0, upDown.z, std);
        aWY += weightY(pl.x, pl.y - 2.0, upDown.w, std);
        aWY += weightY(pl.x + 1.0, pl.y - 1.0, left.x, std);
        aWY += weightY(pl.x, pl.y - 1.0, left.y, std);
        aWY += weightY(pl.x, pl.y, left.z, std);
        aWY += weightY(pl.x + 1.0, pl.y, left.w, std);
        aWY += weightY(pl.x - 1.0, pl.y - 1.0, right.x, std);
        aWY += weightY(pl.x - 2.0, pl.y - 1.0, right.y, std);
        aWY += weightY(pl.x - 2.0, pl.y, right.z, std);
        aWY += weightY(pl.x - 1.0, pl.y, right.w, std);

        float finalY = aWY.y / aWY.x;

        float maxY = max(max(left.y, left.z), max(right.x, right.w));
        float minY = min(min(left.y, left.z), min(right.x, right.w));
        finalY = clamp(EdgeSharpness * finalY, minY, maxY);

        float deltaY = finalY - color.w;
        deltaY = clamp(deltaY, -23.0 / 255.0, 23.0 / 255.0);

        color.xyz = clamp(color.xyz + deltaY, 0.0, 1.0);
    }
    return color.xyz;
}

// rata-ratakan hanya titik yang warnanya hampir sama, jadi tepi tetap tajam
vec3 smoothNear(vec3 base, vec2 uv, vec2 r, float limit) {
    vec3 sum = base;
    float n = 1.0;
    for (int i = 0; i < 4; i++) {
        vec2 d = i == 0 ? vec2(r.x, 0.0) : i == 1 ? vec2(-r.x, 0.0)
            : i == 2 ? vec2(0.0, r.y) : vec2(0.0, -r.y);
        vec3 s = sampleInput(uv + d);
        vec3 diff = abs(s - base);
        float keep = step(max(diff.r, max(diff.g, diff.b)), limit);
        sum += s * keep;
        n += keep;
    }
    return sum / n;
}

vec3 xlSample(vec2 uv, vec2 t) {
    vec3 c = xlUp > 1.5 ? sgsr(uv, t) : xlUp > 0.5 ? bicubic(uv, t) : sampleInput(uv);
    if (xlDeblock > 0.5) {
        c = smoothNear(c, uv, t * 1.5, 0.045);
        float noise = fract(sin(dot(uv, vec2(12.9898, 78.233))) * 437.585);
        c = smoothNear(c, uv, t * (6.0 + noise * 10.0), 0.018) + (noise - 0.5) / 255.0;
    }
    return c;
}

void xlBase() {""", 1),
    ('vec3 center = sampleInput(vTexCoord);', 'vec3 center = xlSample(vTexCoord, texel);', 1),
])

patch(J + 'xstreaming/fsr/FsrVideoProcessor.java', [
    ('program.setFloatUniform("sharpness", mobileSharpness * strengthScale);',
     'program.setFloatUniform("sharpness", mobileSharpness * strengthScale);\n'
     '            program.setFloatUniform("xlUp", xlUp);\n'
     '            program.setFloatUniform("xlDeblock", xlDeblock);', 1),
    ('    public static volatile float xlSat = 1f;\n',
     '    public static volatile float xlSat = 1f;\n'
     '    public static volatile float xlUp = 0f;\n'
     '    public static volatile float xlDeblock = 0f;\n', 1),
])
more = ''
for name, field in (('xlUpscale', 'xlUp'), ('xlDeblock', 'xlDeblock')):
    more += f"""    @ReactProp(name = \"{name}\", defaultFloat = 0f)
    public void set_{name}(RTCFsrVideoView view, float value) {{
        com.xstreaming.fsr.FsrVideoProcessor.{field} = value;
    }}

"""
patch(J + 'oney/WebRTCModule/RTCFsrVideoViewManager.java', [
    ('    @ReactProp(name = \"enhancementMode\")', more + '    @ReactProp(name = \"enhancementMode\")', 1),
])

patch(N, [
    ('const xlSat = xl.xl_sat2 ?? 50;', 'const xlSat = xl.xl_sat2 ?? 50;\n  const xlUp = xl.xl_up ?? 0;\n  const xlDeblock = xl.xl_deblock ? 1 : 0;\n  const xlFilter = xlUp > 0 || xlDeblock > 0;', 1),
    ('xlSharp > 0 || xlBright !== 50', 'xlFilter || xlSharp > 0 || xlBright !== 50', 1),
    ('fsrSharpness={xlSharp > 0 ? xlSharp / 5 : fsrSharpness}',
     'fsrSharpness={xlSharp > 0 || xlFilter ? xlSharp / 5 : fsrSharpness}', 1),
    ("enhancementMode={xlSharp > 0 ? 'sharp' : imageEnhancementMode}",
     "enhancementMode={xlSharp > 0 || xlFilter ? 'sharp' : imageEnhancementMode}", 1),
    ('{...{xlBrightness:', '{...{xlUpscale: xlUp, xlDeblock, xlBrightness:', 1),
])
patch(X, [('        <XLRow title="Rasio aspek"', """        <XLRow title="Upscaler" value={['Mati', 'Bicubic', 'SGSR 1'][settings.xl_up ?? 0]}
          on={!!settings.xl_up} onPress={() => onChange({xl_up: ((settings.xl_up ?? 0) + 1) % 3})} />
        <XLRow title="Deblock + Deband" value={onOff(!!settings.xl_deblock)}
          on={!!settings.xl_deblock}
          onPress={() => onChange({xl_deblock: !settings.xl_deblock})} />
        <XLRow title="Rasio aspek\"""", 1)])
# mediump di GPU Mali tidak cukup teliti untuk menghitung posisi piksel
patch('android/app/src/main/assets/fsr/2.0/adaptive_sharpen_fragment.glsl', [
    ('precision mediump float;', '#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif', 1),
])
print('PATCH TAHAP 12 OK')

# ===== Tahap 13: slider kekuatan filter, slider grafik langsung diterapkan =====
FS = 'android/app/src/main/assets/fsr/2.0/adaptive_sharpen_fragment.glsl'
patch(FS, [
    ('uniform float xlDeblock;\n', 'uniform float xlDeblock;\nuniform float xlPower;\n', 1),
    # 50% = setelan asli Qualcomm
    ('clamp(EdgeSharpness * finalY, minY, maxY)', 'clamp(EdgeSharpness * (0.5 + xlPower) * finalY, minY, maxY)', 1),
    ('clamp(deltaY, -23.0 / 255.0, 23.0 / 255.0)', 'clamp(deltaY, -46.0 / 255.0 * xlPower, 46.0 / 255.0 * xlPower)', 1),
    ('xlUp > 0.5 ? bicubic(uv, t) : sampleInput(uv);',
     'xlUp > 0.5 ? clamp(mix(sampleInput(uv), bicubic(uv, t), xlPower * 2.0), 0.0, 1.0) : sampleInput(uv);', 1),
    ('if (xlDeblock > 0.5) {', 'if (xlDeblock > 0.001) {', 1),
    ('t * 1.5, 0.045)', 't * 1.5, 0.045 * xlDeblock)', 1),
    ('0.018)', '0.018 * xlDeblock)', 1),
])
patch(J + 'xstreaming/fsr/FsrVideoProcessor.java', [
    ('program.setFloatUniform("xlDeblock", xlDeblock);',
     'program.setFloatUniform("xlDeblock", xlDeblock);\n            program.setFloatUniform("xlPower", xlPower);', 1),
    ('    public static volatile float xlDeblock = 0f;\n',
     '    public static volatile float xlDeblock = 0f;\n    public static volatile float xlPower = 0.5f;\n', 1),
])
patch(J + 'oney/WebRTCModule/RTCFsrVideoViewManager.java', [
    ('    @ReactProp(name = \"enhancementMode\")', """    @ReactProp(name = \"xlPower\", defaultFloat = 0.5f)
    public void set_xlPower(RTCFsrVideoView view, float value) {
        com.xstreaming.fsr.FsrVideoProcessor.xlPower = value;
    }

    @ReactProp(name = \"enhancementMode\")""", 1),
])
patch(N, [
    ('const xlDeblock = xl.xl_deblock ? 1 : 0;', 'const xlDeblock = (xl.xl_clean ?? 0) / 50;', 1),
    ('{...{xlUpscale: xlUp, xlDeblock,', '{...{xlUpscale: xlUp, xlDeblock, xlPower: (xl.xl_power ?? 50) / 100,', 1),
])
sub(X, r"        <XLRow title=\"Deblock \+ Deband\"[\s\S]*?/>\n", lambda m: """        {!!settings.xl_up && (
          <XLSlider live title="Kekuatan upscaler" min={0} max={100} def={50}
            value={settings.xl_power ?? 50} onDone={(v: number) => onChange({xl_power: v})} />
        )}
        <XLSlider live title="Deblock + Deband" min={0} max={100} def={0}
          value={settings.xl_clean ?? 0} onDone={(v: number) => onChange({xl_clean: v})} />
""")
patch(X, [
    ("value, unit = '', onDone}: any) => {", "value, unit = '', onDone, live}: any) => {", 1),
    ('  const last = React.useRef(value);\n', '  const last = React.useRef(value);\n  const sent = React.useRef(0);\n', 1),
    # diterapkan selagi digeser, dibatasi agar tidak membebani
    ("""    if (t.type === 'up') {
      onDone(next);
    }""", """    if (t.type === 'up' || (live && Date.now() - sent.current > 80)) {
      sent.current = Date.now();
      onDone(next);
    }""", 1),
    ('<XLSlider key={key} title={title}', '<XLSlider live key={key} title={title}', 1),
])
print('PATCH TAHAP 13 OK')

# ===== Tahap 14: slider langsung di native, ketajaman penuh 0-100 =====
V = TC + 'XLiteTouchView.java'
patch(V, [
    ('    public boolean onTouchEvent(MotionEvent event) {\n', '''    public boolean onTouchEvent(MotionEvent event) {
        if (xlKey != null && getWidth() > 0) {
            float ratio = Math.max(0f, Math.min(1f, event.getX() / getWidth()));
            float v = xlMin + ratio * (xlMax - xlMin);
            if (Math.abs(v - xlDef) <= (xlMax - xlMin) * 0.05f) {
                v = xlDef;
            }
            com.xstreaming.fsr.FsrVideoProcessor.xlLive(xlKey, Math.round(v));
        }
''', 1),
])
patch(V, [('    @Override\n    public boolean onTouchEvent', '''    String xlKey;
    float xlMin;
    float xlMax;
    float xlDef;

    @Override
    public boolean onTouchEvent''', 1)])
props = '    @ReactProp(name = "xlKey")\n    public void setXlKey(XLiteTouchView view, String value) {\n        view.xlKey = value;\n    }\n\n'
for p_name, field in (('xlMin', 'xlMin'), ('xlMax', 'xlMax'), ('xlDef', 'xlDef')):
    props += f'    @ReactProp(name = "{p_name}")\n    public void set_{field}(XLiteTouchView view, float value) {{\n        view.{field} = value;\n    }}\n\n'
patch(TC + 'XLiteTouchViewManager.java', [
    ('import com.facebook.react.uimanager.ThemedReactContext;\n',
     'import com.facebook.react.uimanager.ThemedReactContext;\nimport com.facebook.react.uimanager.annotations.ReactProp;\n', 1),
    ('    @Override\n    public Map<String, Object>', props + '    @Override\n    public Map<String, Object>', 1),
])
P = J + 'xstreaming/fsr/FsrVideoProcessor.java'
patch(P, [
    ('    public static volatile float xlPower = 0.5f;\n', '''    public static volatile float xlPower = 0.5f;
    public static volatile float xlSharpLive = -1f;

    public static void xlLive(String key, float v) {
        switch (key) {
            case "xl_sharp": xlSharpLive = v / 50f; break;
            case "xl_bright2": xlBright = (v - 50f) / 100f; break;
            case "xl_contrast2": xlContrast = 1f + (v - 50f) / (v > 50f ? 50f : 100f); break;
            case "xl_sat2": xlSat = v / 50f; break;
            case "xl_power": xlPower = v / 100f; break;
            case "xl_clean": xlDeblock = v / 50f; break;
            default: break;
        }
    }
''', 1),
    ('program.setFloatUniform("sharpness", mobileSharpness * strengthScale);',
     'program.setFloatUniform("sharpness",\n                    (xlSharpLive >= 0f ? xlSharpLive : mobileSharpness) * strengthScale);', 1),
    ('        mobileSharpness = clamped;\n', '        mobileSharpness = clamped;\n        xlSharpLive = -1f;\n', 1),
])

patch(X, [
    ("if (t.type === 'up' || (live && Date.now() - sent.current > 80)) {", "if (t.type === 'up') {", 1),
    ('<TouchArea style={StyleSheet.absoluteFill} onXlTouch={touch} />\n      </View>\n    </View>\n  );\n};\n\nconst XLRow',
     '<TouchArea style={StyleSheet.absoluteFill} onXlTouch={touch}\n          {...{xlKey: live, xlMin: min, xlMax: max, xlDef: def}} />\n      </View>\n    </View>\n  );\n};\n\nconst XLRow', 1),
    ('<XLSlider live key={key}', '<XLSlider live={key} key={key}', 1),
    ('<XLSlider live title="Kekuatan upscaler"', '<XLSlider live="xl_power" title="Kekuatan upscaler"', 1),
    ('<XLSlider live title="Deblock + Deband"', '<XLSlider live="xl_clean" title="Deblock + Deband"', 1),
])
patch(N, [
    # nilai 0-100 dipetakan ke 0-2 milik shader (sebelumnya sudah mentok di 10)
    ('xlSharp / 5 : fsrSharpness', 'xlSharp / 50 : fsrSharpness', 1),
    # jalur filter disiapkan selama panel terbuka supaya geseran pertama langsung terlihat
    ('const xlFilter = xlUp > 0 || xlDeblock > 0;', 'const xlFilter = xlUp > 0 || xlDeblock > 0 || xlPanel;', 1),
])
print('PATCH TAHAP 14 OK')

# ===== Tahap 15: ketajaman diperbaiki, sentuh native & tombol aktif dari awal =====
# view Android sudah membagi nilai dengan 10, jadi 0-100 harus dikirim sebagai 0-20
patch(N, [('xlSharp / 50 : fsrSharpness', 'xlSharp / 5 : fsrSharpness', 1)])
# setSharpness dipanggil tiap frame, jadi tidak boleh membatalkan nilai geseran di situ
patch(J + 'xstreaming/fsr/FsrVideoProcessor.java', [
    ('        mobileSharpness = clamped;\n        xlSharpLive = -1f;\n', '        mobileSharpness = clamped;\n', 1),
])
patch(J + 'oney/WebRTCModule/RTCFsrVideoView.java', [
    ('        fsrSharpness = sharpness;\n',
     '        fsrSharpness = sharpness;\n        com.xstreaming.fsr.FsrVideoProcessor.xlSharpLive = -1f;\n', 1),
])
patch(N, [
    ('() => !!getSettings().native_touch,', '() => (getSettings() as any).xl_touch !== false,', 1),
    ('onTouch={() => setTouchMode(!touchMode)} />',
     'onTouch={() => {\n            changeXl({xl_touch: !touchMode});\n            setTouchMode(!touchMode);\n          }} />', 1),
    ('if (portraitMode || _settings.show_virtual_gamead) {\n            setShowVirtualGamepad(true);\n          }',
     'setShowVirtualGamepad(true);', 1),
])
print('PATCH TAHAP 15 OK')

# ===== Tahap 16: tahan tombol lalu geser = putar kamera =====
patch(X, [
    ('const PlainButton = ({button, opacity, onPressIn, onPressOut}: any) => {',
     """// Tombol tetap tertekan; kalau jari digeser, geserannya juga memutar kamera.
const useDragLook = (handler: any, onMove: any) => {
  const settings: any = getSettings();
  const look = useLook(settings.xl_sens ?? 2, onMove ?? (() => {}));
  const g = React.useRef<any>(null);
  return (e: any) => {
    handler(e);
    const t = e.nativeEvent;
    if (settings.xl_drag === false) {
      return;
    }
    if (t.type === 'down') {
      if (!g.current) {
        g.current = {id: t.id, x: t.x, y: t.y, on: false};
      }
      return;
    }
    const s = g.current;
    if (!s || t.id !== s.id) {
      return;
    }
    // jarak minimum supaya ketukan biasa tidak menggoyang kamera
    if (!s.on && t.type !== 'up' && Math.hypot(t.x - s.x, t.y - s.y) > 14) {
      s.on = true;
      look({nativeEvent: {type: 'down', id: t.id, x: t.x, y: t.y}});
    } else if (s.on) {
      look(e);
    }
    if (t.type === 'up') {
      g.current = null;
    }
  };
};

const PlainButton = ({button, opacity, onPressIn, onPressOut, onStickMove}: any) => {""", 1),
    ('  return (\n    <View\n      style={{position: \'absolute\', zIndex: 10, left: button.x, top: button.y, opacity}}>',
     '  const drag = useDragLook(touch, onStickMove);\n  return (\n    <View\n      style={{position: \'absolute\', zIndex: 10, left: button.x, top: button.y, opacity}}>', 1),
    ('<TouchArea style={StyleSheet.absoluteFill} onXlTouch={touch} />\n    </View>\n  );\n};\n',
     '<TouchArea style={StyleSheet.absoluteFill} onXlTouch={drag} />\n    </View>\n  );\n};\n', 1),
    ('const WwmBow = ({button, opacity, onPressIn, onPressOut}: any) => {',
     'const WwmBow = ({button, opacity, onPressIn, onPressOut, onStickMove}: any) => {', 1),
    ('    <Box button={button} opacity={opacity} onTouch={onTouch}>\n      <ComboFace button={button} active={aim} />',
     '    <Box button={button} opacity={opacity} onTouch={drag}>\n      <ComboFace button={button} active={aim} />', 1),
    ('        <XLRow title="Geser layar = kamera"', """        <XLRow title="Geser dari tombol" value={onOff(settings.xl_drag !== false)}
          on={settings.xl_drag !== false}
          onPress={() => onChange({xl_drag: settings.xl_drag === false})} />
        <XLRow title="Geser layar = kamera\"""", 1),
])
# hook harus dipanggil sebelum return milik tombol busur
sub(X, r"(\n    touch\(e\);\n  \};\n)(  return \(\n    <Box button=\{button\} opacity=\{opacity\} onTouch=\{drag\}>)",
    lambda m: m[1] + '  const drag = useDragLook(onTouch, onStickMove);\n' + m[2])
print('PATCH TAHAP 16 OK')

# ===== Tahap 17: percobaan laporan frame ke server (Asli / Rutin / Mati) =====
# getSettings dibaca di tiap putaran, jadi ganti mode langsung berlaku
patch(N, [
    ("""          setTimeout(() => {
            sendFrame();
          }, 2000);
""", """          setTimeout(() => {
            if ((getSettings() as any).xl_feedback !== 2) {
              sendFrame();
            }
          }, 2000);
""", 1),
    ("""            frameTimer.current = setInterval(() => {
              sendFrame();
            }, 10 * 1000);
""", """            let tick = 0;
            frameTimer.current = setInterval(() => {
              tick += 1;
              const mode = (getSettings() as any).xl_feedback ?? 0;
              // Asli: tiap 10 detik. Rutin: 10 kali per detik. Mati: tidak dikirim.
              if (mode === 1 || (mode === 0 && tick % 100 === 0)) {
                sendFrame();
              }
            }, 100);
""", 1),
])
patch(X, [('        <Text style={ui.section}>KONTROL</Text>\n', """        <Text style={ui.section}>JARINGAN (PERCOBAAN)</Text>
        <XLRow title="Laporan frame" value={['Asli', 'Rutin', 'Mati'][settings.xl_feedback ?? 0]}
          on={!!settings.xl_feedback}
          onPress={() => onChange({xl_feedback: ((settings.xl_feedback ?? 0) + 1) % 3})} />
        <Text style={ui.section}>KONTROL</Text>
""", 1)])
print('PATCH TAHAP 17 OK')

# ===== Tahap 18: tahan resolusi (minta ulang ke server saat turun) =====
patch(N, [('const video_format = settings.video_format;\n', """const video_format = settings.video_format;

  React.useEffect(() => {
    const timer = setInterval(() => {
      const now: any = getSettings();
      if (!now.xl_hold_res) {
        return;
      }
      webrtcClient?.getStreamState?.().then((res: any) => {
        const size = /(\\d{3,})\\D+(\\d{3,})/.exec(res?.resolution || '');
        const chosen = Number(now.resolution);
        const target = chosen === 1081 ? 1080 : chosen;
        if (size && Number(size[2]) < target) {
          const control: any = webrtcClient.getChannelProcessor('control');
          control?.sendResolutionUpdate?.(target as any);
        }
      }).catch(() => {});
    }, 4000);
    return () => clearInterval(timer);
  }, [webrtcClient]);
""", 1)])
patch(X, [('        <XLRow title="Laporan frame"', """        <XLRow title="Tahan resolusi" value={onOff(!!settings.xl_hold_res)}
          on={!!settings.xl_hold_res}
          onPress={() => onChange({xl_hold_res: !settings.xl_hold_res})} />
        <XLRow title="Laporan frame\"""", 1)])
print('PATCH TAHAP 18 OK')

# ===== Tahap 19: kunci WiFi performa tinggi, pemulihan setelah keluar-masuk =====
M = J + 'xstreaming/MainActivity.java'
patch(M, [
    ('    checkAndEmitGamepadConnection();\n  }\n\n  private void checkAndEmitGamepadConnection',
     '''    checkAndEmitGamepadConnection();

    // cegah WiFi masuk mode hemat daya selama aplikasi terbuka
    try {
      if (xlWifiLock == null) {
        android.net.wifi.WifiManager wifi = (android.net.wifi.WifiManager)
            getApplicationContext().getSystemService(Context.WIFI_SERVICE);
        int mode = Build.VERSION.SDK_INT >= 29
            ? android.net.wifi.WifiManager.WIFI_MODE_FULL_LOW_LATENCY
            : android.net.wifi.WifiManager.WIFI_MODE_FULL_HIGH_PERF;
        xlWifiLock = wifi.createWifiLock(mode, "xlite");
        xlWifiLock.setReferenceCounted(false);
      }
      xlWifiLock.acquire();
    } catch (Exception e) {
      Log.w("XLite", "WifiLock gagal", e);
    }
  }

  private void checkAndEmitGamepadConnection''', 1),
    ('  protected void onPause() {\n', '''  protected void onPause() {
    try {
      if (xlWifiLock != null && xlWifiLock.isHeld()) {
        xlWifiLock.release();
      }
    } catch (Exception ignored) {}
''', 1),
    ('  @Override\n  protected void onResume() {', '  private android.net.wifi.WifiManager.WifiLock xlWifiLock;\n\n  @Override\n  protected void onResume() {', 1),
])
# izin yang dibutuhkan kunci WiFi
MF = 'android/app/src/main/AndroidManifest.xml'
if os.path.exists(MF):
    xml = open(MF, encoding='utf-8').read()
    if 'android.permission.WAKE_LOCK' not in xml:
        xml = xml.replace('<application', '<uses-permission android:name="android.permission.WAKE_LOCK" />\n    <application', 1)
        open(MF, 'w', encoding='utf-8').write(xml)

patch(N, [
    # minta frame utuh baru begitu aplikasi dibuka lagi
    ('          const now = getFrameFeedbackNowMs();\n          resolutionGuardStartedAtRef.current = now;\n',
     """          [300, 1500].forEach(delay => setTimeout(() => {
            activeWebrtcClientRef.current?.requestVideoKeyframe(true);
          }, delay));
          const now = getFrameFeedbackNowMs();
          resolutionGuardStartedAtRef.current = now;
""", 1),
    # tahan resolusi tidak memaksa terus kalau jaringan memang sedang jelek
    ('  React.useEffect(() => {\n    const timer = setInterval(() => {\n      const now: any = getSettings();\n',
     '  React.useEffect(() => {\n    let low = 0;\n    const timer = setInterval(() => {\n      const now: any = getSettings();\n', 1),
    ("""        if (size && Number(size[2]) < target) {
          const control""", """        if (size && Number(size[2]) >= target) {
          low = 0;
        }
        // 3 kali berturut-turut, lalu cukup sekali per menit
        if (size && Number(size[2]) < target && (++low <= 3 || low % 15 === 0)) {
          const control""", 1),
])
print('PATCH TAHAP 19 OK')

# ===== Tahap 20: laporan frame nyata (per frame dari decoder) =====
with open(J + 'xstreaming/webrtc/XLFrames.java', 'w', encoding='utf-8') as f:
    f.write('''package com.xstreaming.webrtc;

import com.facebook.react.ReactApplication;
import com.facebook.react.bridge.Arguments;
import com.facebook.react.bridge.ReactContext;
import com.facebook.react.bridge.WritableArray;
import com.facebook.react.modules.core.DeviceEventManagerModule;

import java.util.ArrayDeque;

// Mencatat waktu tiap frame: diterima, lalu selesai didekode.
final class XLFrames {
    private static final ArrayDeque<long[]> pending = new ArrayDeque<>();
    private static final ArrayDeque<double[]> done = new ArrayDeque<>();
    private static long lastSend;

    static synchronized void received(long captureNs) {
        pending.add(new long[]{captureNs, System.nanoTime()});
        while (pending.size() > 120) pending.poll();
    }

    static synchronized void decoded(long timestampNs) {
        long[] item = pending.poll();
        // buang frame yang dilewati decoder
        while (item != null && item[0] < timestampNs - 1_000_000L && !pending.isEmpty()) {
            item = pending.poll();
        }
        if (item == null) return;
        // nomor frame 90 kHz dihitung dari waktu decoder
        double rtp = (double) (((item[0] / 1000L) * 90000L + 500000L) / 1000000L);
        long now = System.nanoTime();
        done.add(new double[]{rtp, item[1], now});
        if (now - lastSend < 50_000_000L) return;
        lastSend = now;
        WritableArray list = Arguments.createArray();
        double[] d;
        while ((d = done.poll()) != null) {
            list.pushDouble(d[0]);
            list.pushDouble((now - d[1]) / 1e6);
            list.pushDouble((now - d[2]) / 1e6);
        }
        try {
            ReactContext context = ((ReactApplication) com.xstreaming.MainActivity.instance.getApplication())
                    .getReactNativeHost().getReactInstanceManager().getCurrentReactContext();
            if (context != null) {
                context.getJSModule(DeviceEventManagerModule.RCTDeviceEventEmitter.class).emit("xlFrames", list);
            }
        } catch (Throwable ignored) {
        }
    }
}
''')
patch(J + 'xstreaming/webrtc/LowLatencyVideoDecoder.java', [
    ('            decodeCallback.onDecodedFrame(frame, time, qp);\n',
     '            XLFrames.decoded(frame.getTimestampNs());\n            decodeCallback.onDecodedFrame(frame, time, qp);\n', 1),
    ('        return delegate.decode(frame, info);\n',
     '        if (frame != null) {\n            XLFrames.received(frame.captureTimeNs);\n        }\n        return delegate.decode(frame, info);\n', 1),
])
patch(N, [
    ('(getSettings() as any).xl_feedback !== 2) {', '!((getSettings() as any).xl_feedback >= 2)) {', 1),
    ('const video_format = settings.video_format;\n', """const video_format = settings.video_format;

  React.useEffect(() => {
    const listener = DeviceEventEmitter.addListener('xlFrames', (list: number[]) => {
      if ((getSettings() as any).xl_feedback !== 3) {
        return;
      }
      const input: any = webrtcClient?.getChannelProcessor?.('input');
      if (!input) {
        return;
      }
      const now = getFrameFeedbackNowMs();
      for (let i = 0; i + 2 < list.length; i += 3) {
        const arrived = now - list[i + 1];
        input.addProcessedFrame({
          serverDataKey: list[i],
          firstFramePacketArrivalTimeMs: arrived,
          frameSubmittedTimeMs: arrived,
          frameDecodedTimeMs: now - list[i + 2],
          expectedDisplayTime: now + 1,
        });
        xlFrameCount.value += 1;
      }
    });
    return () => listener.remove();
  }, [webrtcClient]);
""", 1),
    ("wwmLayout} from '../components/XLite';", "wwmLayout, xlFrameCount} from '../components/XLite';", 1),
])
patch(X, [
    ("value={['Asli', 'Rutin', 'Mati'][settings.xl_feedback ?? 0]}",
     "value={['Asli', 'Rutin', 'Mati', `Nyata (${xlFrameCount.value})`][settings.xl_feedback ?? 0]}", 1),
    ('(settings.xl_feedback ?? 0) + 1) % 3', '(settings.xl_feedback ?? 0) + 1) % 4', 1),
])
open(X, 'a', encoding='utf-8').write('\nexport const xlFrameCount = {value: 0};\n')
print('PATCH TAHAP 20 OK')

# ===== Tahap 21: level H264 tinggi pada offer ke server; laporan Nyata jadi bawaan =====
patch(N, [
    ('              .sendSDPOffer(offer)\n',
     """              .sendSDPOffer({
                sdp: (getSettings() as any).xl_level
                  ? String(offer.sdp).replace(
                      /(profile-level-id=[0-9a-fA-F]{4})([0-9a-fA-F]{2})/g,
                      (all: string, head: string, level: string) =>
                        parseInt(level, 16) < 0x33 ? head + '33' : all,
                    )
                  : offer.sdp,
              })
""", 1),
    ('!((getSettings() as any).xl_feedback >= 2)) {', '((getSettings() as any).xl_feedback ?? 3) < 2) {', 1),
    ('const mode = (getSettings() as any).xl_feedback ?? 0;', 'const mode = (getSettings() as any).xl_feedback ?? 3;', 1),
    ('if ((getSettings() as any).xl_feedback !== 3) {', 'if (((getSettings() as any).xl_feedback ?? 3) !== 3) {', 1),
])
patch(X, [
    ('[settings.xl_feedback ?? 0]}', '[settings.xl_feedback ?? 3]}', 1),
    ('((settings.xl_feedback ?? 0) + 1) % 4', '((settings.xl_feedback ?? 3) + 1) % 4', 1),
    ('        <XLRow title="Tahan resolusi"', """        <XLRow title="Level H264 tinggi (masuk ulang)" value={onOff(!!settings.xl_level)}
          on={!!settings.xl_level}
          onPress={() => onChange({xl_level: !settings.xl_level})} />
        <XLRow title="Tahan resolusi\"""", 1),
])
print('PATCH TAHAP 21 OK')

# ===== Tahap 22: minta bitrate di offer yang dikirim ke server (0 = tidak diubah) =====
patch(N, [
    ('              .sendSDPOffer({\n                sdp: ', '              .sendSDPOffer({\n                sdp: xlAskBitrate(', 1),
    ('                  : offer.sdp,\n              })\n', '                  : offer.sdp),\n              })\n', 1),
])
open(N, 'a', encoding='utf-8').write(r"""
function xlAskBitrate(sdp: string): string {
  const kbps = Number((getSettings() as any).xl_bitrate || 0) * 1000;
  if (!kbps) {
    return sdp;
  }
  return String(sdp)
    .split(/(?=^m=)/m)
    .map(part => {
      if (!part.startsWith('m=video')) {
        return part;
      }
      return part
        .replace(/^b=.*\r\n/gm, '')
        .replace(/^(c=.*\r\n)/m, `$1b=AS:${kbps}\r\nb=TIAS:${kbps * 1000}\r\n`)
        .replace(/^(a=fmtp:\d+ (?!apt=).*?)(\r?)$/gm,
          `$1;x-google-min-bitrate=${Math.round(kbps / 2)};x-google-start-bitrate=${kbps};x-google-max-bitrate=${kbps}$2`);
    })
    .join('');
}
""")
patch(X, [('        <XLRow title="Tahan resolusi"', """        <XLSlider title="Minta bitrate, 0 = auto (masuk ulang)" min={0} max={50} def={0}
          unit=" Mbps" value={settings.xl_bitrate ?? 0}
          onDone={(v: number) => onChange({xl_bitrate: v})} />
        <XLRow title="Tahan resolusi\"""", 1)])
print('PATCH TAHAP 22 OK')

# ===== Tahap 23: percobaan meminta ukuran 4K (bawaan mati) =====
patch(S, [
    ('const width = Math.round((height * aspect) / 2) * 2;', """let width = Math.round((height * aspect) / 2) * 2;
  if ((getSettings() as any).xl_4k) {
    height = 2160;
    width = Math.round((height * aspect) / 2) * 2;
  }""", 1),
])
s4k = open(S, encoding='utf-8').read()
if 'const height' in s4k:
    open(S, 'w', encoding='utf-8').write(s4k.replace('const height', 'let height', 1))
patch(X, [('        <XLRow title="Tahan resolusi"', """        <XLRow title="Minta 4K (masuk ulang)" value={onOff(!!settings.xl_4k)}
          on={!!settings.xl_4k} onPress={() => onChange({xl_4k: !settings.xl_4k})} />
        <XLRow title="Tahan resolusi\"""", 1)])
print('PATCH TAHAP 23 OK')

# ===== Tahap 24: menu selalu potret, layar penuh di game dipulihkan otomatis =====
import glob as xlglob
for path in xlglob.glob('src/**/*.ts*', recursive=True):
    text = open(path, encoding='utf-8').read()
    if 'Orientation.unlockAllOrientations()' in text:
        open(path, 'w', encoding='utf-8').write(
            text.replace('Orientation.unlockAllOrientations()', 'Orientation.lockToPortrait()'))
# kunci potret sejak aplikasi dibuka (TV tidak diubah)
open('src/App.tsx', 'a', encoding='utf-8').write("""
if (!require('react-native').Platform.isTV) {
  require('react-native-orientation-locker').default.lockToPortrait();
}
""")
F = J + 'xstreaming/FullScreenManager.java'
text = open(F, encoding='utf-8').read()
text, on = re.subn(r'(void immersiveModeOn\(\)\s*\{\n)', r'\1        xlImmersive = true;\n', text)
text, off = re.subn(r'(void immersiveModeOff\(\)\s*\{\n)', r'\1        xlImmersive = false;\n', text)
text, cls = re.subn(r'(class FullScreenManager[^{]*\{\n)', r'\1    public static volatile boolean xlImmersive = false;\n', text)
if (on, off, cls) != (1, 1, 1):
    raise SystemExit('PATCH GAGAL FullScreenManager.java: %s' % ((on, off, cls),))
open(F, 'w', encoding='utf-8').write(text)
patch(J + 'xstreaming/MainActivity.java', [
    ('  protected void onCreate(Bundle savedInstanceState) {\n', '''  protected void onCreate(Bundle savedInstanceState) {
    // tombol navigasi muncul lagi (dialog, volume, dll) -> sembunyikan kembali
    getWindow().getDecorView().setOnSystemUiVisibilityChangeListener(visibility -> xlFullScreen(800));
''', 1),
    ('  public static MainActivity instance;\n', '''  public static MainActivity instance;

  private void xlFullScreen(long delay) {
    final android.view.View view = getWindow().getDecorView();
    view.postDelayed(() -> {
      if (FullScreenManager.xlImmersive) {
        view.setSystemUiVisibility(android.view.View.SYSTEM_UI_FLAG_LAYOUT_STABLE
            | android.view.View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
            | android.view.View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
            | android.view.View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
            | android.view.View.SYSTEM_UI_FLAG_FULLSCREEN
            | android.view.View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
      }
    }, delay);
  }

  @Override
  public void onWindowFocusChanged(boolean hasFocus) {
    super.onWindowFocusChanged(hasFocus);
    if (hasFocus) {
      xlFullScreen(100);
    }
  }
''', 1),
])
print('PATCH TAHAP 24 OK')

# ===== Tahap 25: buang fitur yang tidak berpengaruh, matikan pop-up update =====
# baris panel dihapus; nilai yang terlanjur tersimpan juga diabaikan
for title in ('<XLSlider title="Minta bitrate', '<XLRow title="Level H264', '<XLRow title="Minta 4K', '<XLRow title="Laporan frame'):
    sub(X, r'        ' + re.escape(title) + r'[\s\S]*?/>\n', lambda m: '')
patch(N, [
    ('(getSettings() as any).xl_level\n', 'false\n', 1),
    ('Number((getSettings() as any).xl_bitrate || 0) * 1000', '0', 1),
    ('((getSettings() as any).xl_feedback ?? 3) < 2) {', 'false) {', 1),
    ('const mode = (getSettings() as any).xl_feedback ?? 3;', 'const mode: number = 3;', 1),
    ('if (((getSettings() as any).xl_feedback ?? 3) !== 3) {', 'if (!isConnected.current) {', 1),
])
patch(S, [('if ((getSettings() as any).xl_4k) {', 'if (false) {', 1)])
patch('src/pages/SettingsGroup.tsx', [
    ('      items.map(item => ({\n        id: item.name,\n',
     """      items
        .filter(item => !['xcloud_bitrate_mode', 'native_touch', 'show_virtual_gamead'].includes(item.name))
        .map(item => ({
        id: item.name,\n""", 1),
])
patch('src/App.tsx', [('!settings.check_update || updateCheckedRef.current', 'true || updateCheckedRef.current', 1)])
print('PATCH TAHAP 25 OK')

# ===== Tahap 26: pilihan jenis ketajaman (Adaptif, AMD CAS, AMD RCAS, Luma) =====
FS = 'android/app/src/main/assets/fsr/2.0/adaptive_sharpen_fragment.glsl'
patch(FS, [
    ('void xlBase() {', 'uniform float xlMode;\n\nvoid xlBase() {', 1),
    ('    gl_FragColor = vec4(enhanced, 1.0);\n}\n', """    float amount = clamp(sharpness * 0.5, 0.0, 1.0);
    vec3 ring = north + south + west + east;
    vec3 mn = min(min(north, south), min(west, east));
    vec3 mx = max(max(north, south), max(west, east));
    if (xlMode > 2.5) {
        // LumaSharpen 1.5 (SweetFX, CeeJay.dk, MIT). pattern 1, clamp 0.035
        vec2 h = texel * 0.5;
        vec3 soft = 0.25 * (sampleInput(vTexCoord + vec2(h.x, -h.y)) + sampleInput(vTexCoord - h) +
            sampleInput(vTexCoord + h) + sampleInput(vTexCoord - vec2(h.x, -h.y)));
        vec3 k = vec3(0.2126, 0.7152, 0.0722) * (2.0 * amount) * (0.5 / 0.035);
        float sl = clamp(dot(center - soft, k) + 0.5, 0.0, 1.0);
        enhanced = center + (0.07 * sl - 0.035);
    } else if (xlMode > 1.5) {
        // FsrRcasF dari ffx_fsr1.h. Copyright (c) 2021 Advanced Micro Devices, Inc. (MIT)
        vec3 hitMin = min(mn, center) / max(4.0 * mx, vec3(0.0001));
        vec3 hitMax = (1.0 - max(mx, center)) / min(4.0 * mn - 4.0, vec3(-0.0001));
        vec3 l = max(-hitMin, hitMax);
        float lobe = max(-0.1875, min(max(l.r, max(l.g, l.b)), 0.0)) * amount;
        enhanced = (lobe * ring + center) / (4.0 * lobe + 1.0);
    } else if (xlMode > 0.5) {
        // CasFilter (sharpen only) dari ffx_cas.h. Copyright (c) 2020 Advanced Micro Devices, Inc. (MIT)
        vec3 b = north * north, d = west * west, e = center * center;
        vec3 f = east * east, h = south * south;
        vec3 lo = min(min(d, min(e, f)), min(b, h));
        vec3 hi = max(max(d, max(e, f)), max(b, h));
        vec3 amp = sqrt(clamp(min(lo, 1.0 - hi) / max(hi, vec3(0.0001)), 0.0, 1.0));
        float w = amp.g * (-1.0 / mix(8.0, 5.0, amount));
        vec3 cas = sqrt(clamp(((b + d + f + h) * w + e) / (1.0 + 4.0 * w), 0.0, 1.0));
        enhanced = mix(center, cas, min(amount * 20.0, 1.0));
    }
    gl_FragColor = vec4(clamp(enhanced, 0.0, 1.0), 1.0);
}
""", 1),
])
patch(J + 'xstreaming/fsr/FsrVideoProcessor.java', [
    ('program.setFloatUniform("xlPower", xlPower);',
     'program.setFloatUniform("xlPower", xlPower);\n            program.setFloatUniform("xlMode", xlMode);', 1),
    ('    public static volatile float xlPower = 0.5f;\n',
     '    public static volatile float xlPower = 0.5f;\n    public static volatile float xlMode = 0f;\n', 1),
])
patch(J + 'oney/WebRTCModule/RTCFsrVideoViewManager.java', [
    ('    @ReactProp(name = \"enhancementMode\")', """    @ReactProp(name = \"xlMode\", defaultFloat = 0f)
    public void set_xlMode(RTCFsrVideoView view, float value) {
        com.xstreaming.fsr.FsrVideoProcessor.xlMode = value;
    }

    @ReactProp(name = \"enhancementMode\")""", 1),
])
patch(N, [('xlPower: (xl.xl_power ?? 50) / 100,', 'xlPower: (xl.xl_power ?? 50) / 100, xlMode: xl.xl_sharp_mode ?? 0,', 1)])
patch(X, [('        <XLRow title="Upscaler"', """        <XLRow title="Jenis ketajaman"
          value={['Adaptif', 'AMD CAS', 'AMD RCAS', 'LumaSharpen'][settings.xl_sharp_mode ?? 0]}
          on={!!settings.xl_sharp_mode}
          onPress={() => onChange({xl_sharp_mode: ((settings.xl_sharp_mode ?? 0) + 1) % 4})} />
        <XLRow title="Upscaler\"""", 1)])
print('PATCH TAHAP 26 OK')

# ===== Tahap 27: NVIDIA NVSharpen (dari NIS_Scaler.h) =====
patch(FS, [
    ('uniform float xlMode;\n', """uniform float xlMode;

// NVSharpen dari NVIDIA Image Scaling (NIS_Scaler.h), Copyright (c) NVIDIA, lisensi MIT.
// Konstanta mengikuti konfigurasi SDR bawaan NIS.
float nisUsm(float a, float b, float c, float d, float e, float strength, float limit) {
    float y = clamp((-0.6001 * b + 1.2002 * c - 0.6001 * d) * strength, -limit, limit);
    float ac = max(max(a, b), c) - min(min(a, b), c);
    float bc = max(max(c, d), e) - min(min(c, d), e);
    float ratio = max(ac, bc) / (min(ac, bc) + 0.0001);
    return y * (1.0 - clamp((ratio - 2.0) * 0.125, 0.0, 1.0));
}

float nisSharpen(vec2 uv, vec2 t, float amount) {
    #define P(r, c) dot(sampleInput(uv + vec2(float(c) - 2.0, float(r) - 2.0) * t), vec3(0.2126, 0.7152, 0.0722))
    float p00 = P(0, 0), p02 = P(0, 2), p04 = P(0, 4);
    float p11 = P(1, 1), p12 = P(1, 2), p13 = P(1, 3);
    float p20 = P(2, 0), p21 = P(2, 1), p22 = P(2, 2), p23 = P(2, 3), p24 = P(2, 4);
    float p31 = P(3, 1), p32 = P(3, 2), p33 = P(3, 3);
    float p42 = P(4, 2);

    float slider = amount - 0.5;
    float up = step(0.0, slider);
    float sMin = max(0.0, 0.4 + slider * mix(1.0, 1.25, up) * 1.1);
    float sMax = 1.6 + slider * mix(1.75, 1.25, up) * 1.8;
    float lMin = max(0.1, 0.14 + slider * mix(1.0, 1.25, up) * 0.32);
    float lMax = 0.5 + slider * mix(1.0, 1.25, up) * 0.6;
    float scaleY = 1.0 - clamp((p22 - 0.45) / 0.45, 0.0, 1.0);
    float strength = scaleY * (sMax - sMin) + sMin;
    float limit = (scaleY * (lMax - lMin) + lMin) * p22;

    // arah tepi (GetEdgeMap) pada 3x3 tengah
    float g0 = abs(p11 + p12 + p13 - p31 - p32 - p33);
    float g45 = abs(p21 + p11 + p12 - p32 - p33 - p23);
    float g90 = abs(p11 + p21 + p31 - p13 - p23 - p33);
    float g135 = abs(p21 + p31 + p32 - p12 - p13 - p23);
    float aMax = max(g0, g90), aMin = min(g0, g90);
    float bMax = max(g45, g135), bMin = min(g45, g135);
    if (aMax + bMax == 0.0) {
        return 0.0;
    }
    float e = min(aMax / (aMax + bMax), 1.0);
    bool ca = aMax > aMin * 2.201 && aMax > 0.0625 && aMax > bMin;
    bool cb = bMax > bMin * 2.201 && bMax > 0.0625 && bMax > aMin;
    float ea = (ca && cb) ? e : 1.0;
    float eb = (ca && cb) ? 1.0 - e : 1.0;
    float sum = 0.0;
    if (ca) {
        sum += ea * (aMax == g0 ? nisUsm(p02, p12, p22, p32, p42, strength, limit)
            : nisUsm(p20, p21, p22, p23, p24, strength, limit));
    }
    if (cb) {
        sum += eb * (bMax == g45
            ? nisUsm(p11, 0.5 * (p21 + p12), p22, 0.5 * (p32 + p23), p33, strength, limit)
            : nisUsm(p31, 0.5 * (p32 + p21), p22, 0.5 * (p23 + p12), p13, strength, limit));
    }
    return sum;
}
""", 1),
    ('    if (xlMode > 2.5) {', """    if (xlMode > 3.5) {
        enhanced = center + nisSharpen(vTexCoord, texel, amount) * min(amount * 20.0, 1.0);
    } else if (xlMode > 2.5) {""", 1),
])
patch(X, [("'AMD RCAS', 'LumaSharpen']", "'AMD RCAS', 'LumaSharpen', 'NVIDIA NIS']", 1),
          ('((settings.xl_sharp_mode ?? 0) + 1) % 4', '((settings.xl_sharp_mode ?? 0) + 1) % 5', 1)])
print('PATCH TAHAP 27 OK')

# ===== Tahap 28: FSR 1 EASU, koreksi chroma 4:2:0, kejernihan detail (bawaan mati) =====
patch(FS, [
    ('vec3 xlSample(vec2 uv, vec2 t) {', """// FsrEasuF dari ffx_fsr1.h. Copyright (c) 2021 Advanced Micro Devices, Inc. (MIT)
void easuSet(inout vec2 dir, inout float len, float w, float a, float b, float c, float d, float e) {
    float lenX = 1.0 / max(max(abs(d - c), abs(c - b)), 0.00001);
    float dirX = d - b;
    dir.x += dirX * w;
    lenX = clamp(abs(dirX) * lenX, 0.0, 1.0);
    len += lenX * lenX * w;
    float lenY = 1.0 / max(max(abs(e - c), abs(c - a)), 0.00001);
    float dirY = e - a;
    dir.y += dirY * w;
    lenY = clamp(abs(dirY) * lenY, 0.0, 1.0);
    len += lenY * lenY * w;
}

void easuTap(inout vec3 aC, inout float aW, vec2 off, vec2 dir, vec2 len, float lob, float clp, vec3 c) {
    vec2 v = vec2(off.x * dir.x + off.y * dir.y, off.x * -dir.y + off.y * dir.x) * len;
    float d2 = min(dot(v, v), clp);
    float wB = 0.4 * d2 - 1.0;
    float wA = lob * d2 - 1.0;
    wB *= wB;
    wA *= wA;
    wB = 1.5625 * wB - 0.5625;
    float w = wB * wA;
    aC += c * w;
    aW += w;
}

vec3 easu(vec2 uv, vec2 t) {
    vec2 p = uv / t - 0.5;
    vec2 fp = floor(p);
    vec2 pp = p - fp;
    vec2 o = (fp + 0.5) * t;
    #define S(x, y) sampleInput(o + vec2(x, y) * t)
    #define L(c) (c.b * 0.5 + (c.r * 0.5 + c.g))
    vec3 b = S(0.0, -1.0), c = S(1.0, -1.0), e = S(-1.0, 0.0), f = S(0.0, 0.0);
    vec3 g = S(1.0, 0.0), h = S(2.0, 0.0), i = S(-1.0, 1.0), j = S(0.0, 1.0);
    vec3 k = S(1.0, 1.0), l = S(2.0, 1.0), n = S(0.0, 2.0), q = S(1.0, 2.0);
    vec2 dir = vec2(0.0);
    float len = 0.0;
    easuSet(dir, len, (1.0 - pp.x) * (1.0 - pp.y), L(b), L(e), L(f), L(g), L(j));
    easuSet(dir, len, pp.x * (1.0 - pp.y), L(c), L(f), L(g), L(h), L(k));
    easuSet(dir, len, (1.0 - pp.x) * pp.y, L(f), L(i), L(j), L(k), L(n));
    easuSet(dir, len, pp.x * pp.y, L(g), L(j), L(k), L(l), L(q));
    float dirR = dot(dir, dir);
    bool zro = dirR < 1.0 / 32768.0;
    dirR = zro ? 1.0 : inversesqrt(dirR);
    dir.x = zro ? 1.0 : dir.x;
    dir *= dirR;
    len = len * 0.5;
    len *= len;
    float stretch = dot(dir, dir) / max(abs(dir.x), abs(dir.y));
    vec2 len2 = vec2(1.0 + (stretch - 1.0) * len, 1.0 - 0.5 * len);
    float lob = 0.5 + ((1.0 / 4.0 - 0.04) - 0.5) * len;
    float clp = 1.0 / lob;
    vec3 min4 = min(min(f, g), min(j, k));
    vec3 max4 = max(max(f, g), max(j, k));
    vec3 aC = vec3(0.0);
    float aW = 0.0;
    easuTap(aC, aW, vec2(0.0, -1.0) - pp, dir, len2, lob, clp, b);
    easuTap(aC, aW, vec2(1.0, -1.0) - pp, dir, len2, lob, clp, c);
    easuTap(aC, aW, vec2(-1.0, 1.0) - pp, dir, len2, lob, clp, i);
    easuTap(aC, aW, vec2(0.0, 1.0) - pp, dir, len2, lob, clp, j);
    easuTap(aC, aW, -pp, dir, len2, lob, clp, f);
    easuTap(aC, aW, vec2(-1.0, 0.0) - pp, dir, len2, lob, clp, e);
    easuTap(aC, aW, vec2(1.0, 1.0) - pp, dir, len2, lob, clp, k);
    easuTap(aC, aW, vec2(2.0, 1.0) - pp, dir, len2, lob, clp, l);
    easuTap(aC, aW, vec2(2.0, 0.0) - pp, dir, len2, lob, clp, h);
    easuTap(aC, aW, vec2(1.0, 0.0) - pp, dir, len2, lob, clp, g);
    easuTap(aC, aW, vec2(1.0, 2.0) - pp, dir, len2, lob, clp, q);
    easuTap(aC, aW, vec2(0.0, 2.0) - pp, dir, len2, lob, clp, n);
    return min(max4, max(min4, aC / aW));
}

vec3 xlSample(vec2 uv, vec2 t) {""", 1),
    ('vec3 c = xlUp > 1.5 ?', 'vec3 c = xlUp > 2.5 ? easu(uv, t) : xlUp > 1.5 ?', 1),
    ('uniform float xlMode;\n', 'uniform float xlMode;\nuniform float xlChroma;\nuniform float xlClarity;\n', 1),
    ('    gl_FragColor = vec4(clamp(enhanced, 0.0, 1.0), 1.0);', """    vec3 weights = vec3(0.2126, 0.7152, 0.0722);
    if (xlChroma > 0.001 || xlClarity > 0.001) {
        float y = dot(enhanced, weights);
        vec3 colorSum = vec3(0.0);
        float colorWeight = 0.0001;
        float around = 0.0;
        for (int i = 0; i < 4; i++) {
            vec2 d = i == 0 ? vec2(1.0, 1.0) : i == 1 ? vec2(-1.0, 1.0)
                : i == 2 ? vec2(1.0, -1.0) : vec2(-1.0, -1.0);
            // warna tetangga dipakai hanya kalau terangnya mirip (4:2:0: warna setengah resolusi)
            vec3 near = sampleInput(vTexCoord + d * texel);
            float ny = dot(near, weights);
            float w = max(0.0, 1.0 - abs(ny - y) * 10.0);
            colorSum += (near - ny) * w;
            colorWeight += w;
            around += dot(sampleInput(vTexCoord + d * texel * 4.0), weights);
        }
        vec3 chroma = mix(enhanced - y, colorSum / colorWeight, xlChroma * min(colorWeight, 1.0));
        float detail = clamp(y - around * 0.25, -0.15, 0.15) * xlClarity * 0.7;
        enhanced = vec3(y + detail) + chroma;
    }
    gl_FragColor = vec4(clamp(enhanced, 0.0, 1.0), 1.0);""", 1),
])
P = J + 'xstreaming/fsr/FsrVideoProcessor.java'
patch(P, [
    ('program.setFloatUniform("xlMode", xlMode);',
     'program.setFloatUniform("xlMode", xlMode);\n            program.setFloatUniform("xlChroma", xlChroma);\n            program.setFloatUniform("xlClarity", xlClarity);', 1),
    ('    public static volatile float xlMode = 0f;\n',
     '    public static volatile float xlMode = 0f;\n    public static volatile float xlChroma = 0f;\n    public static volatile float xlClarity = 0f;\n', 1),
    ('            case "xl_clean": xlDeblock = v / 50f; break;\n',
     '            case "xl_clean": xlDeblock = v / 50f; break;\n            case "xl_chroma": xlChroma = v / 100f; break;\n            case "xl_clarity": xlClarity = v / 100f; break;\n', 1),
])
more = ''
for name in ('xlChroma', 'xlClarity'):
    more += f'    @ReactProp(name = "{name}", defaultFloat = 0f)\n    public void set_{name}(RTCFsrVideoView view, float value) {{\n        com.xstreaming.fsr.FsrVideoProcessor.{name} = value;\n    }}\n\n'
patch(J + 'oney/WebRTCModule/RTCFsrVideoViewManager.java', [
    ('    @ReactProp(name = \"enhancementMode\")', more + '    @ReactProp(name = \"enhancementMode\")', 1),
])
patch(N, [
    ('xlMode: xl.xl_sharp_mode ?? 0,', 'xlMode: xl.xl_sharp_mode ?? 0, xlChroma: (xl.xl_chroma ?? 0) / 100, xlClarity: (xl.xl_clarity ?? 0) / 100,', 1),
    ('xlUp > 0 || xlDeblock > 0 || xlPanel;', 'xlUp > 0 || xlDeblock > 0 || xlPanel ||\n    (xl.xl_chroma ?? 0) > 0 || (xl.xl_clarity ?? 0) > 0;', 1),
])
patch(X, [
    ("['Mati', 'Bicubic', 'SGSR 1']", "['Mati', 'Bicubic', 'SGSR 1', 'FSR 1 EASU']", 1),
    ('((settings.xl_up ?? 0) + 1) % 3', '((settings.xl_up ?? 0) + 1) % 4', 1),
    ('{!!settings.xl_up && (', '{(settings.xl_up === 1 || settings.xl_up === 2) && (', 1),
    ('        <XLRow title="Rasio aspek"', """        <XLSlider live="xl_clarity" title="Kejernihan detail" min={0} max={100} def={0}
          value={settings.xl_clarity ?? 0} onDone={(v: number) => onChange({xl_clarity: v})} />
        <XLSlider live="xl_chroma" title="Koreksi warna 4:2:0" min={0} max={100} def={0}
          value={settings.xl_chroma ?? 0} onDone={(v: number) => onChange({xl_chroma: v})} />
        <XLRow title="Rasio aspek\"""", 1),
])
print('PATCH TAHAP 28 OK')

# ===== Tahap 29: stabilisasi gerak (campur dengan frame sebelumnya di bagian diam) =====
text = open(FS, encoding='utf-8').read().rstrip()
if not text.endswith('}'):
    raise SystemExit('PATCH GAGAL: akhir shader tidak dikenali')
open(FS, 'w', encoding='utf-8').write(text[:-1] + """  if (xlStable > 0.001) {
    vec3 prev = texture2D(xlPrev, (gl_FragCoord.xy - xlView.xy) / xlView.zw).rgb;
    vec3 diff = abs(prev - gl_FragColor.rgb);
    float moved = smoothstep(0.02, 0.07, max(diff.r, max(diff.g, diff.b)));
    gl_FragColor.rgb = mix(gl_FragColor.rgb, prev, xlStable * 0.65 * (1.0 - moved));
  }
}
""")
patch(FS, [('uniform float xlSat;\nvoid main() {',
            'uniform float xlSat;\nuniform sampler2D xlPrev;\nuniform float xlStable;\nuniform vec4 xlView;\nvoid main() {', 1)])
patch(P, [
    ('    private boolean drawAdaptiveSharpen(int frameTexture,\n', """    // frame terakhir yang tampil, untuk stabilisasi
    private int xlPrevTex;
    private int xlPrevW;
    private int xlPrevH;
    private final int[] xlViewport = new int[4];

    private void xlPreparePrev() {
        GLES20.glGetIntegerv(GLES20.GL_VIEWPORT, xlViewport, 0);
        if (xlPrevTex == 0) {
            int[] ids = new int[1];
            GLES20.glGenTextures(1, ids, 0);
            xlPrevTex = ids[0];
            GLES20.glActiveTexture(GLES20.GL_TEXTURE1);
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, xlPrevTex);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_LINEAR);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_LINEAR);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);
            GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
            xlPrevW = 0;
        }
    }

    private void xlKeepFrame() {
        if (xlStable <= 0f) {
            xlPrevW = 0;
            return;
        }
        GLES20.glActiveTexture(GLES20.GL_TEXTURE1);
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, xlPrevTex);
        GLES20.glCopyTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGB,
                xlViewport[0], xlViewport[1], xlViewport[2], xlViewport[3], 0);
        GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
        xlPrevW = xlViewport[2];
        xlPrevH = xlViewport[3];
    }

    private boolean drawAdaptiveSharpen(int frameTexture,
""", 1),
    ('            xlColor(program);\n            program.bindAttributesAndUniforms();\n        } catch (GlException | IOException e) {\n            Log.e(TAG, \"Failed to bind adaptive sharpen shader\", e);\n',
     """            xlColor(program);
            xlPreparePrev();
            boolean ready = xlPrevW == xlViewport[2] && xlPrevH == xlViewport[3];
            program.setSamplerTexIdUniform("xlPrev", xlPrevTex, 1);
            program.setFloatUniform("xlStable", ready ? xlStable : 0f);
            program.setFloatsUniform("xlView", new float[]{
                    xlViewport[0], xlViewport[1], xlViewport[2], xlViewport[3]});
            program.bindAttributesAndUniforms();
            GLES20.glActiveTexture(GLES20.GL_TEXTURE1);
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, xlPrevTex);
            GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
        } catch (GlException | IOException e) {
            Log.e(TAG, "Failed to bind adaptive sharpen shader", e);
""", 1),
    ('        if (!checkGlError(\"Adaptive sharpen draw failed\")) {\n            return drawPassthrough(frameTexture, transformMatrix);\n        }\n',
     '        if (!checkGlError(\"Adaptive sharpen draw failed\")) {\n            return drawPassthrough(frameTexture, transformMatrix);\n        }\n        xlKeepFrame();\n', 1),
    ('    public static volatile float xlClarity = 0f;\n',
     '    public static volatile float xlClarity = 0f;\n    public static volatile float xlStable = 0f;\n', 1),
    ('            case "xl_clarity": xlClarity = v / 100f; break;\n',
     '            case "xl_clarity": xlClarity = v / 100f; break;\n            case "xl_stable": xlStable = v / 100f; break;\n', 1),
])
patch(J + 'oney/WebRTCModule/RTCFsrVideoViewManager.java', [
    ('    @ReactProp(name = \"enhancementMode\")', '    @ReactProp(name = "xlStable", defaultFloat = 0f)\n    public void set_xlStable(RTCFsrVideoView view, float value) {\n        com.xstreaming.fsr.FsrVideoProcessor.xlStable = value;\n    }\n\n    @ReactProp(name = "enhancementMode")', 1),
])
patch(N, [
    ('xlClarity: (xl.xl_clarity ?? 0) / 100,', 'xlClarity: (xl.xl_clarity ?? 0) / 100, xlStable: (xl.xl_stable ?? 0) / 100,', 1),
    ('(xl.xl_clarity ?? 0) > 0;', '(xl.xl_clarity ?? 0) > 0 || (xl.xl_stable ?? 0) > 0;', 1),
])
patch(X, [('        <XLRow title="Rasio aspek"', """        <XLSlider live="xl_stable" title="Stabilisasi gerak" min={0} max={100} def={0}
          value={settings.xl_stable ?? 0} onDone={(v: number) => onChange({xl_stable: v})} />
        <XLRow title="Rasio aspek\"""", 1)])
print('PATCH TAHAP 29 OK')

# ===== Tahap 30: Anime4K Restore CNN (S), bobot dibaca dari file asli (MIT, bloc97) =====
NN = 'Anime4K_Restore_CNN_S.glsl'
if not os.path.exists(NN):
    raise SystemExit('PATCH GAGAL: upload %s ke halaman utama repo' % NN)
blocks = [b for b in open(NN, encoding='utf-8').read().split('//!DESC') if 'vec4 hook()' in b]
if len(blocks) != 4:
    raise SystemExit('PATCH GAGAL: isi %s tidak dikenali' % NN)
for number, block in enumerate(blocks, 1):
    body = block[block.index('#define go_0'):].strip()
    head = '#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif\n'
    if number == 1:
        head = '#extension GL_OES_EGL_image_external : require\n' + head + 'uniform samplerExternalOES u_tex;\n'
        name = 'MAIN_texOff'
    else:
        head += 'uniform sampler2D u_tex;\n'
        name = {2: 'conv2d_tf_texOff', 3: 'conv2d_1_tf_texOff', 4: 'conv2d_2_tf_texOff'}[number]
    head += 'uniform vec2 u_px;\nvarying vec2 v_uv;\n#define %s(o) texture2D(u_tex, v_uv + (o) * u_px)\n' % name
    # tahap akhir hanya menyimpan selisihnya; ditambahkan ke gambar asli oleh shader utama
    body = body.replace('MAIN_tex(MAIN_pos)', 'vec4(0.0)')
    open('android/app/src/main/assets/fsr/xlnn%d.glsl' % number, 'w', encoding='utf-8').write(
        head + body + '\nvoid main() {\n    gl_FragColor = hook();\n}\n')

open(J + 'xstreaming/fsr/XLNeural.java', 'w', encoding='utf-8').write('''package com.xstreaming.fsr;

import android.content.Context;
import android.opengl.GLES20;
import android.util.Log;

import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.util.Scanner;

// Empat tahap CNN ke tekstur half float. Kalau GPU menolak, fitur mati sendiri.
final class XLNeural {
    private static final int HALF_FLOAT = 0x8D61;
    private static final int EXTERNAL = 0x8D65;
    private final int[] program = new int[4];
    private final int[] texture = new int[4];
    private final int[] frame = new int[4];
    private int blank;
    private int width;
    private int height;
    private boolean broken;
    private final FloatBuffer quad = ByteBuffer.allocateDirect(32)
            .order(ByteOrder.nativeOrder()).asFloatBuffer()
            .put(new float[]{-1, -1, 1, -1, -1, 1, 1, 1});

    int blank() {
        if (blank == 0) {
            int[] id = new int[1];
            GLES20.glGenTextures(1, id, 0);
            blank = id[0];
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, blank);
            GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGBA, 1, 1, 0,
                    GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, null);
        }
        return blank;
    }

    private static int shader(int type, String source) {
        int id = GLES20.glCreateShader(type);
        GLES20.glShaderSource(id, source);
        GLES20.glCompileShader(id);
        int[] ok = new int[1];
        GLES20.glGetShaderiv(id, GLES20.GL_COMPILE_STATUS, ok, 0);
        if (ok[0] == 0) throw new RuntimeException(GLES20.glGetShaderInfoLog(id));
        return id;
    }

    private void build(Context context) throws Exception {
        int vertex = shader(GLES20.GL_VERTEX_SHADER,
                "attribute vec2 a_pos; varying vec2 v_uv;"
                + "void main() { v_uv = a_pos * 0.5 + 0.5; gl_Position = vec4(a_pos, 0.0, 1.0); }");
        for (int i = 0; i < 4; i++) {
            try (InputStream in = context.getAssets().open("fsr/xlnn" + (i + 1) + ".glsl")) {
                String source = new Scanner(in, "UTF-8").useDelimiter("\\\\A").next();
                program[i] = GLES20.glCreateProgram();
                GLES20.glAttachShader(program[i], vertex);
                GLES20.glAttachShader(program[i], shader(GLES20.GL_FRAGMENT_SHADER, source));
                GLES20.glBindAttribLocation(program[i], 0, "a_pos");
                GLES20.glLinkProgram(program[i]);
                int[] ok = new int[1];
                GLES20.glGetProgramiv(program[i], GLES20.GL_LINK_STATUS, ok, 0);
                if (ok[0] == 0) throw new RuntimeException("link " + i);
            }
        }
    }

    private void resize(int w, int h) {
        if (texture[0] == 0) {
            GLES20.glGenTextures(4, texture, 0);
            GLES20.glGenFramebuffers(4, frame, 0);
        }
        for (int i = 0; i < 4; i++) {
            int filter = i == 3 ? GLES20.GL_LINEAR : GLES20.GL_NEAREST;
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, texture[i]);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, filter);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, filter);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE);
            GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);
            GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGBA, w, h, 0,
                    GLES20.GL_RGBA, HALF_FLOAT, null);
            GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, frame[i]);
            GLES20.glFramebufferTexture2D(GLES20.GL_FRAMEBUFFER, GLES20.GL_COLOR_ATTACHMENT0,
                    GLES20.GL_TEXTURE_2D, texture[i], 0);
            if (GLES20.glCheckFramebufferStatus(GLES20.GL_FRAMEBUFFER) != GLES20.GL_FRAMEBUFFER_COMPLETE) {
                throw new RuntimeException("half float tidak didukung");
            }
        }
        width = w;
        height = h;
    }

    // mengembalikan tekstur selisih, atau tekstur kosong kalau gagal
    int run(Context context, int source, int sourceWidth, int sourceHeight, float mode) {
        if (broken || mode < 0.5f) return blank();
        int[] oldFrame = new int[1];
        int[] viewport = new int[4];
        GLES20.glGetIntegerv(GLES20.GL_FRAMEBUFFER_BINDING, oldFrame, 0);
        GLES20.glGetIntegerv(GLES20.GL_VIEWPORT, viewport, 0);
        try {
            if (program[3] == 0) build(context);
            int w = mode > 1.5f ? sourceWidth : sourceWidth / 2;
            int h = mode > 1.5f ? sourceHeight : sourceHeight / 2;
            GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
            if (w != width || h != height) resize(w, h);
            GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, 0);
            quad.position(0);
            GLES20.glEnableVertexAttribArray(0);
            GLES20.glVertexAttribPointer(0, 2, GLES20.GL_FLOAT, false, 0, quad);
            GLES20.glViewport(0, 0, w, h);
            for (int i = 0; i < 4; i++) {
                GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, frame[i]);
                GLES20.glUseProgram(program[i]);
                GLES20.glBindTexture(i == 0 ? EXTERNAL : GLES20.GL_TEXTURE_2D, i == 0 ? source : texture[i - 1]);
                GLES20.glUniform1i(GLES20.glGetUniformLocation(program[i], "u_tex"), 0);
                GLES20.glUniform2f(GLES20.glGetUniformLocation(program[i], "u_px"), 1f / w, 1f / h);
                GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4);
            }
            return texture[3];
        } catch (Exception e) {
            Log.e("XLNeural", "dimatikan", e);
            broken = true;
            return blank();
        } finally {
            while (GLES20.glGetError() != GLES20.GL_NO_ERROR) {
                // error tahap neural tidak boleh mengganggu penajaman
            }
            GLES20.glDisableVertexAttribArray(0);
            GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, oldFrame[0]);
            GLES20.glViewport(viewport[0], viewport[1], viewport[2], viewport[3]);
        }
    }
}
''')

patch(FS, [
    ('vec3 sampleInput(vec2 uv) {\n    return applyHdrToneMap(texture2D(inputTexture, uv).rgb);\n}\n',
     'uniform sampler2D xlRes;\nuniform float xlNeural;\n\nvec3 sampleInput(vec2 uv) {\n    vec3 c = applyHdrToneMap(texture2D(inputTexture, uv).rgb);\n    if (xlNeural > 0.5) {\n        c = clamp(c + texture2D(xlRes, uv).rgb, 0.0, 1.0);\n    }\n    return c;\n}\n', 1),
])
patch(P, [
    ('    private int xlPrevTex;\n', '    private int xlPrevTex;\n    private final XLNeural xlNet = new XLNeural();\n', 1),
    ('            xlPreparePrev();\n', '''            xlPreparePrev();
            int residual = xlNet.run(context, frameTexture, frameWidth, frameHeight, xlNeural);
            program.use();
            program.setSamplerTexIdUniform("xlRes", residual, 2);
            program.setFloatUniform("xlNeural", residual == xlNet.blank() ? 0f : xlNeural);
''', 1),
    ('            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, xlPrevTex);\n            GLES20.glActiveTexture(GLES20.GL_TEXTURE0);\n        } catch',
     '            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, xlPrevTex);\n            GLES20.glActiveTexture(GLES20.GL_TEXTURE2);\n            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, residual);\n            GLES20.glActiveTexture(GLES20.GL_TEXTURE0);\n        } catch', 1),
    ('    public static volatile float xlStable = 0f;\n', '    public static volatile float xlStable = 0f;\n    public static volatile float xlNeural = 0f;\n', 1),
])
patch(J + 'oney/WebRTCModule/RTCFsrVideoViewManager.java', [
    ('    @ReactProp(name = \"enhancementMode\")', '    @ReactProp(name = "xlNeural", defaultFloat = 0f)\n    public void set_xlNeural(RTCFsrVideoView view, float value) {\n        com.xstreaming.fsr.FsrVideoProcessor.xlNeural = value;\n    }\n\n    @ReactProp(name = "enhancementMode")', 1),
])
patch(N, [
    ('xlStable: (xl.xl_stable ?? 0) / 100,', 'xlStable: (xl.xl_stable ?? 0) / 100, xlNeural: xl.xl_neural ?? 0,', 1),
    ('(xl.xl_stable ?? 0) > 0;', '(xl.xl_stable ?? 0) > 0 || (xl.xl_neural ?? 0) > 0;', 1),
])
patch(X, [('        <XLRow title="Rasio aspek"', """        <XLRow title="Neural (Anime4K)" value={['Mati', 'Ringan', 'Penuh'][settings.xl_neural ?? 0]}
          on={!!settings.xl_neural}
          onPress={() => onChange({xl_neural: ((settings.xl_neural ?? 0) + 1) % 3})} />
        <XLRow title="Rasio aspek\"""", 1)])
print('PATCH TAHAP 30 OK')
