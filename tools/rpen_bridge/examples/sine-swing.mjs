// 示例：用 rpen-bridge 生成一段"正弦摆动的单线 + 密度递增"的 8 小节。
// 用法：node tools/rpen_bridge/rpen.mjs script --file tools/rpen_bridge/examples/sine-swing.mjs
//
// 约定：chart 是完整谱面副本，api 提供 bt/note/event 等构造器；
// 返回 {chart, result} 才是新谱面，只 return result 不会生效。

const line = chart.judgeLineList[0];
const layer = line.eventLayers[0];

// 判定线：0.5 拍一格的横向正弦摆动，幅度随时间放大（8 小节内 120 → 320）
const events = [api.event(0, 0, [0, 0, 1], [0, 0, 1])];   // 第 0 拍必须给基线
const steps = 32 * 2;                                    // 8 小节 × 每拍 4 格
for (let i = 0; i < steps; i++) {
  const phase = i / 4;
  const amplitude = 120 + (200 * i) / steps;
  events.push(api.event(
    Math.round(amplitude * Math.sin(phase)),
    Math.round(amplitude * Math.sin(phase + 0.25)),
    [i, 0, 8], [i + 1, 0, 8], 1,                        // easing 1 = 线性
  ));
}
layer.moveXEvents = events;

// 音符：前 4 小节每拍一颗 Tap，后 4 小节加密到每半拍，位置跟着线走
line.notes = [];
let written = 0;
for (let bar = 0; bar < 8; bar++) {
  const perBeat = bar < 4 ? 4 : 8;                       // 每拍 4 格 = 16 分，8 格 = 32 分
  for (let step = 0; step < 4 * perBeat; step++) {
    if (bar >= 4 && step % 2) continue;                  // 后半段只写正拍与反拍，留出空隙
    const beat = bar * 4 + step / perBeat;
    const x = Math.round(320 * Math.sin(beat / 4));
    line.notes.push(api.note(step % perBeat === 0 ? 1 : 4, [Math.floor(beat), Math.round((beat % 1) * 8), 8], x));
    written++;
  }
}
line.numOfNotes = line.notes.length;

return { chart, result: { notes: written, moveX: events.length } };