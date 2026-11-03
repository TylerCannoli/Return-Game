extends Main
## The prologue's Main: the music belongs to the story (PrologueStory starts Terminal
## Breach on the alarm, synced to the cutscene, and keeps it going across checkpoint
## reloads), so only the ambience is set here. See docs/specs/09-prologue-complex.md.


func _start_audio() -> void:
	Ambience.set_default(ambience_bed, 2.0)
	if not Music.is_song(PrologueStory.SONG):
		Music.stop(1.5)
