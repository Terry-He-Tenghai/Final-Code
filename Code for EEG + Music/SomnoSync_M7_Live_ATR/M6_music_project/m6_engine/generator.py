from pathlib import Path
import json, csv, hashlib, math
import pretty_midi

def load_cfg(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def section_for(t):
    for name,a,b in [("A",0,36),("B",36,72),("C",72,108),("D",108,120)]:
        if a <= t < b: return name
    return "outside"

def generate_n1(source_w, config_path, output_path):
    cfg=load_cfg(config_path)
    pm=pretty_midi.PrettyMIDI(str(source_w))
    melody=next(i for i in pm.instruments if "Melody" in i.name)
    chord=next(i for i in pm.instruments if "Chord" in i.name)
    bass=next(i for i in pm.instruments if "Bass" in i.name)
    source_mel=sorted(melody.notes,key=lambda n:(n.start,n.pitch,n.end))
    keep_oct=set(round(float(x),6) for x in cfg["approved_experimental_rules"]["octave_upper_keep_absolute_times_s"])
    delete_specs=cfg["approved_experimental_rules"]["delete_added_event_pitch_times"]
    delete_keys={(x["section"],round(float(x["relative_time_s"]),6),x["pitch"]) for x in delete_specs}
    audit=[]; kept_mel=[]
    for idx,n in enumerate(source_mel):
        sec=section_for(float(n.start))
        rel=round(float(n.start)-{"A":0,"B":36,"C":72,"D":108}.get(sec,0),6)
        pname=pretty_midi.note_number_to_name(n.pitch)
        action="KEEP"; reason="preserve_source_melody_event"
        # remove only the explicitly reviewed G4/F4 short added event in each repeated A/B/C statement
        if (sec,rel,pname) in delete_keys:
            action="REMOVE"; reason="experimental_short_added_event_reduction"
        # in C, thin upper octave only; lower theme note is untouched
        elif sec=="C" and n.pitch>=72:
            lower_exists=any(abs(o.start-n.start)<1e-6 and o.pitch==n.pitch-12 for o in source_mel)
            if lower_exists and round(float(n.start),6) not in keep_oct:
                action="REMOVE"; reason="selective_upper_octave_thinning"
        if action=="REMOVE":
            audit.append({"track":"melody","source_event_id":idx,"start_s":round(n.start,6),"pitch":pname,
                          "action":action,"reason":reason})
            continue
        vel=max(1,min(127,int(round(n.velocity*cfg["approved_experimental_rules"]["velocity_scale"]))))
        kept_mel.append(pretty_midi.Note(velocity=vel,pitch=n.pitch,start=n.start,end=n.end))
        audit.append({"track":"melody","source_event_id":idx,"start_s":round(n.start,6),"pitch":pname,
                      "action":action,"reason":reason,"velocity_in":n.velocity,"velocity_out":vel})
    # Sparse anchor generation: keep selected MusicXML skeleton events in A/B/C,
    # plus four selected C-section octave reinforcements. Keep complete CODA.
    anchor_ids=set(map(int,cfg["approved_experimental_rules"]["anchor_score_event_ids_keep"]))
    # Map MusicXML score sequence to each repeated theme section using exact ordered pitch matching.
    score_pitches=[]
    role_rows={}
    with open(Path(cfg["role_map"]),encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            if "Melody" in row["track"]:
                role_rows[int(row["event_index"])]=row
    src_mel=sorted(melody.notes,key=lambda n:(n.start,n.pitch,n.end))
    section_bounds={"A":(0.0,36.0),"B":(36.0,72.0),"C":(72.0,108.0),"D":(108.0,120.0)}
    # score skeleton pitch order recovered from the ordered score-skeleton IDs in role map
    score_by_id={}
    for idx,row in role_rows.items():
        if row.get("score_skeleton_event_id","")!="":
            score_by_id[int(row["score_skeleton_event_id"])]=int(row["pitch"])
    score_pitches=[score_by_id[k] for k in sorted(score_by_id)]
    if len(score_pitches)!=51:
        raise ValueError(f"Expected 51 MusicXML skeleton events in role map, got {len(score_pitches)}")
    keep_source_ids=set()
    section_mappings={}
    for sec in ("A","B","C"):
        a,b=section_bounds[sec]
        local=[(i,n) for i,n in enumerate(src_mel) if a<=n.start<b]
        # For C, collapse octave partners by using only the lower pitch representative for matching.
        base=[]
        for gi,n in local:
            if sec=="C":
                has_lower=any(abs(o.start-n.start)<1e-6 and o.pitch==n.pitch-12 for _,o in local)
                if has_lower: 
                    continue
            base.append((gi,n))
        j=0; matched={}
        for local_idx,(global_idx,n) in enumerate(base):
            if j<len(score_pitches) and n.pitch==score_pitches[j]:
                matched[j]=global_idx
                j+=1
        if j!=51:
            raise ValueError(f"{sec} theme alignment failed: {j}/51")
        section_mappings[sec]=matched
        for sid in anchor_ids:
            keep_source_ids.add(matched[sid])
    # Keep complete CODA melody.
    for gi,n in enumerate(src_mel):
        if 108.0<=n.start<120.0:
            keep_source_ids.add(gi)
    # Add four selected high-octave reinforcement notes in C only.
    octave_keep=set(round(float(x),6) for x in cfg["approved_experimental_rules"]["c_section_octave_keep_absolute_times_s"])
    for gi,n in enumerate(src_mel):
        if 72.0<=n.start<108.0 and round(float(n.start),6) in octave_keep:
            lower=any(abs(o.start-n.start)<1e-6 and o.pitch==n.pitch-12 for o in src_mel)
            if lower:
                keep_source_ids.add(gi)
    sparse_kept=[]
    sparse_audit=[]
    for gi,n in enumerate(src_mel):
        if gi in keep_source_ids:
            sparse_kept.append(pretty_midi.Note(velocity=n.velocity,pitch=n.pitch,start=n.start,end=n.end))
            sparse_audit.append({"source_event_id":gi,"start_s":round(n.start,6),
                                 "pitch":pretty_midi.note_number_to_name(n.pitch),"action":"KEEP"})
        else:
            sparse_audit.append({"source_event_id":gi,"start_s":round(n.start,6),
                                 "pitch":pretty_midi.note_number_to_name(n.pitch),"action":"REMOVE",
                                 "reason":"not_selected_as_core_anchor_or_coda_or_selected_octave"})
    # Preserve contour but prevent overly short isolated attacks: extend a retained anchor
    # only up to 85% of the gap to the next retained event, never across 18s candidate phrase boundary.
    sparse_kept.sort(key=lambda n:(n.start,n.pitch,n.end))
    for i,n in enumerate(sparse_kept[:-1]):
        nxt=sparse_kept[i+1]
        phrase_end=(math.floor(n.start/18.0)+1)*18.0 if n.start<108 else 120.0
        cap=min(nxt.start-0.06,phrase_end)
        if n.end<cap and nxt.start-n.start>0.5:
            n.end=max(n.end,min(cap,n.start+0.85*(nxt.start-n.start)))
    # Apply soft dynamics to retained melody.
    kept_mel=[pretty_midi.Note(velocity=max(1,min(127,int(round(n.velocity*cfg["approved_experimental_rules"]["velocity_scale"])))),
                               pitch=n.pitch,start=n.start,end=n.end) for n in sparse_kept]
    merge_audit=[]
    new_mel=pretty_midi.Instrument(program=melody.program,name="M6_N1_Melody")
    new_mel.notes=kept_mel

    # Copy chord notes and merge only the three adjacent identical G7 re-articulations.
    chord_notes=[pretty_midi.Note(velocity=n.velocity,pitch=n.pitch,start=n.start,end=n.end) for n in chord.notes]
    merge_starts=cfg["approved_experimental_rules"]["chord_merge_relative_times_s"]
    merged_groups=[]
    for base in merge_starts:
        first=float(base); second=float(base)+1.5
        g1=[n for n in chord_notes if abs(n.start-first)<1e-5]
        g2=[n for n in chord_notes if abs(n.start-second)<1e-5]
        if not g1 or not g2 or sorted(n.pitch for n in g1)!=sorted(n.pitch for n in g2):
            raise ValueError(f"Expected identical consecutive chord voicings at {first} and {second}")
        end=max(n.end for n in g2)
        for n in g1: n.end=end
        chord_notes=[n for n in chord_notes if not (abs(n.start-second)<1e-5)]
        merged_groups.append({"first_onset_s":first,"removed_rearticulation_onset_s":second,
                              "voicing":[pretty_midi.note_number_to_name(p) for p in sorted(n.pitch for n in g1)],
                              "merged_end_s":end})
    new_ch=pretty_midi.Instrument(program=chord.program,name="M6_N1_Chord_Accompaniment")
    scale=cfg["approved_experimental_rules"]["velocity_scale"]
    for n in chord_notes:
        new_ch.notes.append(pretty_midi.Note(velocity=max(1,min(127,int(round(n.velocity*scale)))),
                                             pitch=n.pitch,start=n.start,end=n.end))
    new_bass=pretty_midi.Instrument(program=bass.program,name="M6_N1_Bass_Support")
    for n in bass.notes:
        new_bass.notes.append(pretty_midi.Note(velocity=max(1,min(127,int(round(n.velocity*scale)))),
                                               pitch=n.pitch,start=n.start,end=n.end))
    out=pretty_midi.PrettyMIDI(initial_tempo=80,resolution=pm.resolution)
    out.time_signature_changes=pm.time_signature_changes
    out.key_signature_changes=pm.key_signature_changes
    out.instruments=[new_mel,new_ch,new_bass]
    Path(output_path).parent.mkdir(parents=True,exist_ok=True)
    out.write(str(output_path))
    check=pretty_midi.PrettyMIDI(str(output_path))
    report={
      "status":"CANDIDATE_GENERATED",
      "generator_reads_n1_reference":False,
      "source":"M6 W only + explicit reduction config + reviewed role map",
      "source_event_counts":{"melody":len(melody.notes),"chord":len(chord.notes),"bass":len(bass.notes)},
      "output_event_counts":{"melody":len(new_mel.notes),"chord":len(new_ch.notes),"bass":len(new_bass.notes)},
      "melody_removed":sum(1 for x in sparse_audit if x["action"]=="REMOVE"),
      "anchor_score_event_ids_kept":sorted(anchor_ids),
      "sparse_anchor_audit":sparse_audit,
      "repeated_same_pitch_attacks_merged":len(merge_audit),
      "merge_audit":merge_audit,
      "chord_groups_merged":len(merged_groups),
      "octave_upper_kept":len(keep_oct),
      "velocity_scale":scale,
      "duration_s":check.get_end_time(),
      "merged_chords":merged_groups,
      "event_audit":audit
    }
    Path(output_path).with_suffix(".audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return report
