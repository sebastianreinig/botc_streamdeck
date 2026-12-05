import 'dart:typed_data';
import 'package:flutter_test/flutter_test.dart';
import 'package:sd_game_helper/data/repositories/settings_repository.dart';
import 'package:sd_game_helper/data/services/audio_engine.dart';
import 'package:sd_game_helper/data/services/tts_engine.dart';
import 'package:sd_game_helper/domain/models/board_state.dart';
import 'package:sd_game_helper/ui/features/board/view_models/board_view_model.dart';

class FakeAudioEngine implements AudioEngine {
  PhaseMode? playingMode;
  Duration dayPos = Duration.zero;
  Duration nightPos = Duration.zero;
  double lastVolume = 0.7;
  int bellPlayCount = 0;
  int stopCount = 0;
  final List<Duration> resumedPositions = [];

  @override
  Future<void> init() async {}

  @override
  Future<bool> loadTrack(
    TrackSlot slot, {
    String? filePath,
    Uint8List? bytes,
    String? mimeType,
  }) async =>
      true;

  @override
  Future<void> resetBellToDefault() async {}

  @override
  Future<Duration> playPhase(
    PhaseMode mode, {
    required Duration resumeAt,
    required double volume,
    required double fadeSeconds,
  }) async {
    final prev = playingMode;
    Duration prevPos = Duration.zero;
    if (prev == PhaseMode.day) {
      prevPos = dayPos;
    } else if (prev == PhaseMode.night) {
      prevPos = nightPos;
    }
    playingMode = mode;
    resumedPositions.add(resumeAt);
    return prevPos;
  }

  @override
  Future<Duration> pausePhase(PhaseMode currentMode, {required double fadeSeconds}) async {
    playingMode = null;
    return currentMode == PhaseMode.day ? dayPos : nightPos;
  }

  @override
  Future<void> resumePhase(PhaseMode currentMode, {required double volume, required double fadeSeconds}) async {
    playingMode = currentMode;
  }

  @override
  Future<Duration> stopPhaseMusic(PhaseMode currentMode, {required double fadeSeconds}) async {
    stopCount++;
    playingMode = null;
    return currentMode == PhaseMode.day ? dayPos : nightPos;
  }

  @override
  Future<void> setVolume(double volume) async {
    lastVolume = volume;
  }

  @override
  Future<void> playBell(double volume) async {
    bellPlayCount++;
  }

  @override
  Duration currentPosition(PhaseMode mode) => mode == PhaseMode.day ? dayPos : nightPos;

  @override
  Future<void> dispose() async {}
}

class FakeTtsEngine implements TtsEngine {
  final List<String> spoken = [];

  @override
  Future<void> speak(String text, {required String languageCode}) async {
    spoken.add('$languageCode:$text');
  }

  @override
  Future<void> stop() async {}
}

class MemorySettingsRepository implements SettingsRepository {
  StoredSettings stored = const StoredSettings();

  @override
  Future<StoredSettings> load() async => stored;

  @override
  Future<void> saveDayPositionMs(int ms) async {
    stored = StoredSettings(
      volume: stored.volume,
      fadeDurationSeconds: stored.fadeDurationSeconds,
      timerOptions: stored.timerOptions,
      ttsEnabled: stored.ttsEnabled,
      wakelockEnabled: stored.wakelockEnabled,
      localeCode: stored.localeCode,
      dayPositionMs: ms,
      nightPositionMs: stored.nightPositionMs,
    );
  }

  @override
  Future<void> saveNightPositionMs(int ms) async {
    stored = StoredSettings(
      volume: stored.volume,
      fadeDurationSeconds: stored.fadeDurationSeconds,
      timerOptions: stored.timerOptions,
      ttsEnabled: stored.ttsEnabled,
      wakelockEnabled: stored.wakelockEnabled,
      localeCode: stored.localeCode,
      dayPositionMs: stored.dayPositionMs,
      nightPositionMs: ms,
    );
  }

  @override
  Future<void> saveFadeDuration(double seconds) async {}

  @override
  Future<void> saveLocaleCode(String? code) async {}

  @override
  Future<void> saveTimerOptions(List<int> options) async {}

  @override
  Future<void> saveTrackMetadata({required String slot, String? path, String? name}) async {}

  @override
  Future<void> saveTtsEnabled(bool enabled) async {}

  @override
  Future<void> saveVolume(double volume) async {}

  @override
  Future<void> saveWakelockEnabled(bool enabled) async {}
}

void main() {
  test('Day/Night switching preserves position and long-press resets to 0:00', () async {
    final audio = FakeAudioEngine();
    final tts = FakeTtsEngine();
    final repo = MemorySettingsRepository();
    final vm = BoardViewModel(
      audioEngine: audio,
      ttsEngine: tts,
      settingsRepository: repo,
      onWakelockChanged: (_) async {},
    );
    await vm.init();

    await vm.importTrack(TrackSlot.day, fileName: 'day.mp3', bytes: Uint8List.fromList([1, 2, 3]));
    await vm.importTrack(TrackSlot.night, fileName: 'night.mp3', bytes: Uint8List.fromList([4, 5, 6]));

    await vm.toggleDay();
    expect(vm.state.phase, PhaseMode.day);
    expect(vm.state.isPlaying, isTrue);

    audio.dayPos = const Duration(seconds: 42);
    await vm.toggleNight();
    expect(vm.state.phase, PhaseMode.night);
    expect(vm.state.dayPosition, const Duration(seconds: 42));

    await vm.toggleDay();
    expect(audio.resumedPositions.last, const Duration(seconds: 42));

    await vm.resetTrackPosition(PhaseMode.day);
    expect(vm.state.dayPosition, Duration.zero);
    vm.dispose();
  });

  test('Timer adjustments and stopTimerAndBell stop music and trigger bell', () async {
    final audio = FakeAudioEngine();
    final tts = FakeTtsEngine();
    final repo = MemorySettingsRepository();
    final vm = BoardViewModel(
      audioEngine: audio,
      ttsEngine: tts,
      settingsRepository: repo,
      onWakelockChanged: (_) async {},
    );
    await vm.init();
    await vm.importTrack(TrackSlot.day, fileName: 'day.mp3', bytes: Uint8List.fromList([1, 2, 3]));
    await vm.toggleDay();

    vm.startTimer(5);
    expect(vm.state.isTimerRunning, isTrue);
    expect(vm.state.timerRemainingSeconds, 300);

    await vm.adjustTimerSeconds(30);
    expect(vm.state.timerRemainingSeconds, inInclusiveRange(328, 330));

    await vm.adjustTimerSeconds(-60);
    expect(vm.state.timerRemainingSeconds, inInclusiveRange(268, 270));

    await vm.stopTimerAndBell();
    expect(vm.state.isTimerRunning, isFalse);
    expect(vm.state.isPlaying, isFalse);
    expect(audio.bellPlayCount, 1);
    expect(audio.stopCount, 1);
    vm.dispose();
  });

  test('Lock mode blocks tile actions until unlocked', () async {
    final audio = FakeAudioEngine();
    final tts = FakeTtsEngine();
    final repo = MemorySettingsRepository();
    final vm = BoardViewModel(
      audioEngine: audio,
      ttsEngine: tts,
      settingsRepository: repo,
      onWakelockChanged: (_) async {},
    );
    await vm.init();

    vm.toggleLock();
    expect(vm.state.isLocked, isTrue);

    await vm.ringBellManual();
    vm.startTimer(3);
    expect(audio.bellPlayCount, 0);
    expect(vm.state.isTimerRunning, isFalse);

    vm.toggleLock();
    expect(vm.state.isLocked, isFalse);
    await vm.ringBellManual();
    expect(audio.bellPlayCount, 1);
    vm.dispose();
  });
}
