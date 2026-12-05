import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sd_game_helper/main.dart';
import 'package:sd_game_helper/ui/features/board/view_models/board_view_model.dart';
import 'board_view_model_test.dart';

void main() {
  Future<BoardViewModel> createTestViewModel({String? localeCode}) async {
    final repo = MemorySettingsRepository();
    final vm = BoardViewModel(
      audioEngine: FakeAudioEngine(),
      ttsEngine: FakeTtsEngine(),
      settingsRepository: repo,
      onWakelockChanged: (_) async {},
    );
    await vm.init();
    if (localeCode != null) {
      await vm.setLocaleCode(localeCode);
    }
    return vm;
  }

  testWidgets('Phone portrait (390x844) renders 3-column grid in German without overflow', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);

    final vm = await createTestViewModel(localeCode: 'de');
    await tester.pumpWidget(SocialDeductionApp(viewModel: vm));
    await tester.pumpAndSettle();

    expect(find.text('Social Deduction Game Helper'), findsOneWidget);
    expect(find.text('Nacht'), findsOneWidget);
    expect(find.text('Tag'), findsOneWidget);
    expect(find.text('10 Min'), findsOneWidget);
    final grid = tester.widget<GridView>(find.byType(GridView));
    final delegate = grid.gridDelegate as SliverGridDelegateWithFixedCrossAxisCount;
    expect(delegate.crossAxisCount, 3);
    expect(tester.takeException(), isNull);
  });

  testWidgets('Tablet landscape (1024x768) renders 5-column grid in English without overflow', (tester) async {
    tester.view.physicalSize = const Size(1024, 768);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);

    final vm = await createTestViewModel(localeCode: 'en');
    await tester.pumpWidget(SocialDeductionApp(viewModel: vm));
    await tester.pumpAndSettle();

    expect(find.text('Night'), findsOneWidget);
    expect(find.text('Day'), findsOneWidget);
    expect(find.text('10 min'), findsOneWidget);
    final grid = tester.widget<GridView>(find.byType(GridView));
    final delegate = grid.gridDelegate as SliverGridDelegateWithFixedCrossAxisCount;
    expect(delegate.crossAxisCount, 5);
    expect(tester.takeException(), isNull);
  });
}
