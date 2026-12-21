$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$lines = @(
"What if you could teach a chip a protocol nobody documented? We gave it a simulated threshold switch. All it can do is send bits and watch replies.",
"The first guess has just one state. Watch the switch disagree on the fourth bit.",
"The host adds states. The chip tests the new rules against the same hidden device.",
"A longer probe breaks the eight state guess. Even thirteen states miss one distinction.",
"After three hundred and forty three queries, fourteen states suffice. Each one has two possible inputs.",
"Now disconnect the switch. Twenty eight rules fit in a single memory bank. The chip answers for it.",
"Ten thousand fresh transactions unlock the switch, change a register, read it back, and run repeated conversions. Both copies agree.",
"Every reachable pair agrees from reset. This checks symbols, not physical timing.",
"Now we break the original. At high gain, a conversion returns zero when it should return one.",
"The chip listens without driving. The recorder freezes the first mismatch. Look at clock six hundred and forty three.",
"Bit thirteen marks the fault. The separate witness tells us the state, the expected bit, and the observed bit.",
"Other protocols can run together. Three lanes handle serial echo and a clocked reply. A fourth provides input. Both outputs match the isolated runs.",
"Here, one start command handles a hundred and twenty eight exchanges. The clock frames each byte. There is no chip select recovery.",
"Here is the actual routed layout, with four static memory banks in a hundred and thirty nanometer process.",
"All ten prechecks passed. The equivalence proof paired over thirty eight hundred flip flops. This is pre fabrication evidence.",
"Try the live Signal Lab. Choose a machine and watch the compiled hardware discover its rules, right in your browser."
)
New-Item -ItemType Directory -Force build/movie | Out-Null
for ($i=0;$i -lt $lines.Count;$i++){
    $speaker = [System.Speech.Synthesis.SpeechSynthesizer]::new()
    $speaker.SelectVoice("Microsoft Zira Desktop")
    $speaker.Rate = 3
    $speaker.SetOutputToWaveFile((Join-Path (Get-Location) "build/movie/$i.wav"))
    $speaker.Speak($lines[$i])
    $speaker.Dispose()
}
