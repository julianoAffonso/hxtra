Analysis scripts of the study round (they print the tables of FINDINGS.md). Run from the folder that holds the
`pairs/` output of study_pairs.py / study_exp.py, with SUBOCT_TOOLS set to the folder of the tools:
    SUBOCT_TOOLS=<tools/suboct> python -I <tools/suboct>/study_scripts/agg.py
agg: per-kind timing, attack brightness, decay; agg2: pitch start and wobble; agg3: level against the guitar's stroke;
spec: 1/3-octave profile; envs: envelope shape; hit2 <variant>: right / wrong note; wob: v6 pitch against the guitar's
partial; repeat: re-articulation depth; wrong, smear (smear is NOT valid, see FINDINGS), lightbass: a played dub bass;
expsum: the experiments' table.
