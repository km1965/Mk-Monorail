# Exemples de projets MED

Le projet de démonstration est généré par `med.core.demo.demo_project()` et chargé automatiquement au démarrage de l'interface.

Pour le sauvegarder au format JSON échangeable :

```powershell
.\.venv\Scripts\python.exe -c "from med.core.demo import demo_project; from pathlib import Path; Path('examples/demo_project.json').write_text(demo_project().model_dump_json(indent=2), encoding='utf-8')"
```

Le fichier obtenu peut être réimporté via *Fichier → Importer JSON...*.

Les hypothèses du projet de démonstration sont explicitement marquées « à confirmer par le bureau d'études » : elles ne constituent pas des valeurs normatives.
