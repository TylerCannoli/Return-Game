class_name Chatter
extends RefCounted
## Subtitled radio chatter / dialogue through the Story overlay, one line after
## another in real time. A line is "text" (said by the default speaker) or
## "SPEAKER|text". Stops early if [param source] leaves the tree.
## See docs/specs/09-prologue-complex.md ("Fear of Rhett").


## Seconds a line stays up: a reading-speed estimate.
static func line_seconds(text: String) -> float:
	return clampf(1.2 + text.length() * 0.055, 2.0, 4.5)


## Splits "SPEAKER|text" (or "text") into [speaker, text].
static func parse(line: String, default_speaker: String) -> PackedStringArray:
	var bar: int = line.find("|")
	if bar < 0:
		return PackedStringArray([default_speaker, line])
	return PackedStringArray([line.substr(0, bar), line.substr(bar + 1)])


## Says each line in turn (fire and forget; don't await unless you want to wait).
static func play(source: Node, lines: Array[String], default_speaker: String = "RADIO", first_delay: float = 0.0) -> void:
	if source == null or lines.is_empty():
		return
	var story: Node = source.get_tree().root.get_node_or_null("Story")
	if story == null:
		return
	if first_delay > 0.0:
		await source.get_tree().create_timer(first_delay, true, false, true).timeout
	for line: String in lines:
		if not is_instance_valid(source) or not source.is_inside_tree():
			return
		var p: PackedStringArray = parse(line, default_speaker)
		var secs: float = line_seconds(p[1])
		# Radio traffic gets a push-to-talk squelch; spoken lines (Rhett, the target) don't.
		if p[0] in ["RADIO", "COMMAND", "GATE"]:
			var sfx: Node = source.get_tree().root.get_node_or_null("Sfx")
			if sfx != null:
				sfx.call("play", "radio_squelch", -10.0, 0.05)
		story.call("say", p[0], p[1], secs)
		await source.get_tree().create_timer(secs + 0.15, true, false, true).timeout
