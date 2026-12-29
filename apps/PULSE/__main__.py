"""Hexane Pulse Apex RC3. Installs separately from Lunar and PULSE Pro."""
import tempfile,hashlib,os,sys,subprocess,shutil,zipfile,venv
from pathlib import Path
home=Path.home()
project=home/'Documents/Pulse/Project'
data=Path(os.environ.get('XDG_DATA_HOME') or home/'.local/share')
apps=data/'applications'
desktop=apps/'com.hexane.Pulse.desktop'
python=project/'.venv/bin/python'
source=project/'pulse.py'
def run(*args,**opts):
    subprocess.run(args,check=True,**opts)
def main():
    if os.getuid()==0:sys.exit("Run as your desktop user without sudo.")
    if sys.argv[1:] not in ([],['--install-only']):sys.exit("Use no arguments to install and launch or --install-only.")
    if not data.is_absolute() or any(c in str(project) for c in '"$%\n\r`\\'):sys.exit('Unsupported user path.')
    with zipfile.ZipFile(sys.argv[0]) as bundle:
        files={n:bundle.read(n) for n in ['pulse.py','pulse.svg']}
    compile(files['pulse.py'],'pulse.py','exec')
    entry=f"""[Desktop Entry]
Type=Application
Name=Hexane Pulse
Comment=PULSE Apex hardware dashboard
Exec="{python}" -I "{source}"
Icon={project}/pulse.svg
StartupWMClass=com.hexane.Pulse
Terminal=false
Categories=System;Monitor;
"""
    if (project.is_dir() and not project.is_symlink() and desktop.is_file()
        and desktop.read_text()==entry and python.is_file() and source.is_file()
        and not source.is_symlink() and hashlib.sha256(source.read_bytes()).hexdigest()=='d4c248288907449f1dd4c0d39f2268607352b015f712a31eadd163320afa2134'
        and (project/'pulse.svg').read_bytes()==files['pulse.svg']):
        with tempfile.TemporaryDirectory(dir=project) as tmp:
            staged=Path(tmp)/'pulse.py'
            staged.write_bytes(files['pulse.py'])
            run(python,'-I','-c','import runpy,sys;runpy.run_path(sys.argv[1])',staged)
            staged.replace(source)
        print("Updated Pulse sensor handling.")
    elif project.is_dir() and not project.is_symlink() and desktop.is_file() and desktop.read_text()==entry and all((project/k).is_file() and (project/k).read_bytes()==v for k,v in files.items()) and python.is_file():
        print('Already installed.')
    else:
        for path in (project,desktop,apps/'hexane-pulse.desktop'):
            if path.exists() or path.is_symlink():sys.exit(f'Existing Pulse files preserved at {path}.')
        apps.mkdir(parents=True,exist_ok=True)
        project.mkdir(mode=0o700,parents=True)
        created=False
        try:
            venv.EnvBuilder(with_pip=True).create(project/'.venv')
            run(python,'-I','-m','pip','install','--disable-pip-version-check','--only-binary=:all:','PySide6-Essentials==6.12.1','psutil==7.2.2')
            for name,body in files.items():(project/name).write_bytes(body)
            run(python,'-I','-c','import runpy,sys;runpy.run_path(sys.argv[1])',source)
            with desktop.open('x') as handle:
                created=True
                handle.write(entry)
        except BaseException:
            if created:desktop.unlink(missing_ok=True)
            shutil.rmtree(project)
            raise
        if shutil.which('update-desktop-database'):subprocess.run(['update-desktop-database',apps],check=False)
        print('Installed Hexane Pulse Apex RC3.',flush=True)
    if len(sys.argv)==1:os.execl(python,str(python),'-I',str(source))
if __name__=='__main__':
    try:main()
    except Exception as e:sys.exit(f'Pulse install failed — {e}. Check python3-venv and internet access.')
