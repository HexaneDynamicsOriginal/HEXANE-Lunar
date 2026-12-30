"""Run with system Python. No live desktop profile access."""
import os,runpy,tempfile,subprocess
from pathlib import Path
from uuid import uuid4

with tempfile.TemporaryDirectory() as d:
    ident=str(uuid4())
    root=Path(d)
    os.environ.update(GSETTINGS_SCHEMA_DIR=d,GSETTINGS_BACKEND='memory',XDG_STATE_HOME=d)
    (root/'profiles.gschema.xml').write_text(f"""<schemalist>
    <schema id="org.gnome.Terminal.ProfilesList" path="/org/gnome/terminal/legacy/profiles:/">
      <key name="list" type="as"><default>['{ident}']</default></key>
      <key name="default" type="s"><default>'{ident}'</default></key>
    </schema>
    <schema id="org.gnome.Terminal.Legacy.Profile">
      <key name="use-transparent-background" type="b"><default>false</default></key>
      <key name="use-theme-transparency" type="b"><default>true</default></key>
      <key name="background-transparency-percent" type="i"><default>50</default></key>
    </schema></schemalist>""")
    subprocess.run(['glib-compile-schemas','--strict',d],check=True)
    g=runpy.run_path(str(Path(__file__).with_name('app_glass.py')))
    def run(mode):
        g['change'](*g['profile'](),mode,g['STATE'])
    p=g['profile']()[1]
    p.set_int('background-transparency-percent',24)
    before=g['values'](p)
    run('--apply')
    assert g['values'](p)==g['TARGET']
    run('--apply')
    p.set_int('background-transparency-percent',26)
    try:run('--undo')
    except ValueError:pass
    else:raise AssertionError()
    p.set_int('background-transparency-percent',15)
    run('--undo')
    assert g['values'](p)==before and p.get_user_value('use-transparent-background') is None
    assert not g['STATE'].exists()
