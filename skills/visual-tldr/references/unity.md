# Unity projects

Everything in this skill works for a Unity project as for any other. Two things come on top. `viz diff` reads scenes, prefabs and assets with the names from the C# scripts, so a report about a change shows "Damage 12 → 18" instead of lines of YAML. And `viz unity` reads the content of the project: items, settings, prefabs, scenes. It needs text assets (*Edit > Project Settings > Editor > Asset Serialization: Force Text*, which is the default) and neither the editor nor a licence.

```
viz unity --project "<project>"                          which kinds of content there are, and how many
viz unity --project "<project>" --type ItemDefinition    its fields with units, what they hold, who points at it
viz unity --project "<project>" --show "<asset>"         one asset, prefab or scene in readable form
```

Below `--type` stand two lists worth reading: content that nothing hands out or that lies in a prefab nobody places, and saved values whose field is gone from the script. Both go by the files that are there: in a clone without all scenes, or where code loads things by name, look before you write it down as a fact.

Names and texts from Unity Localization show as ids. The string tables have the words: `… Shared Data.asset` the key of each id, `…_en.asset` its text. A small script can put them into a set.

## Writing a set

```
viz unity --project "<project>" --type ItemDefinition --out "<report>/items.json" --fields "name=displayName,icon,price,damage=attack.damage?,heals?"
viz unity --project "<project>" --type ShopCatalog --rows offers --out "<report>/shop.json" --fields "id=item,price"
```

- `--fields` picks and renames. `a.b` reaches into a struct, `?` leaves out zero, no and none, so that a card shows only what a thing really has. Without `--fields` it writes all that differs between the assets.
- `--rows` writes the rows of a list instead of the assets. With `id=<the field that refers to the item>` a row adds its values to that item; if several rows name the same one, it gets their `count`. `--as ItemDefinition` helps where a field holds a prefab and the item's data sits on it.
- `--match loot,chance` shows only the fields that talk about something, which helps with types of a hundred fields. `--skip "Template*"` leaves assets out that are no content. `--tips` takes the tooltips along as explanations of the fields.
- `--link "drops=loot.item"` writes links of a kind of your own.
- `--folder "<folder>"` looks only there.
- Without `--out` nothing is written, so look first.
- The export fills `group` with the asset's folder. If that says nothing to a player, set your own `group`, or `null`, in a second file.
- `icon` and other pictures are taken from the project; `Sheet.png#rope_0` is one sprite of a sheet.

`viz refresh` runs these commands again, says which values are different, and which sentences in the report still name an old one.

## Ready views

Each of these writes a view into a file with `--out x.json`, and a chapter takes it by its name (`"views": ["curves.json"]`):

- `--type T --curves`: the AnimationCurves of a type
- `--animator "<controller>"`: the states of an animator controller as a diagram
- `--plan "<scene or prefab>" --floor 0..3`: a map from above of what really stands there, one for each floor. Scenes that the game loads together share one world, so several of them fit on one map
- `--history "<asset>" --match sight,hear`: how the values of an asset changed from commit to commit. Compare that with what notes and playtests asked for.
- `--graph`: all content and who refers to whom, with sizes and what nothing uses

To read: `--tree "<prefab>"` prints the objects of a prefab or scene, `--missing` lists references whose file is gone with the commit that deleted it, `--show "<asset>" --out values.json` writes all values of one asset for a script of your own.

## In reports about code

- Settings live in assets. "It sees up to 18 m" explains more than "it checks the view range", and the value in the asset beats the default in the code.
- `viz scan` knows about fields that Unity fills in and methods that it calls (`Update`, `OnTriggerEnter`), so they don't show as unused. Names in prefabs, scenes and animation events count as uses too.
- Packages and bought assets are left out where they can be told; correct the rest with `viz project --leave-out "Assets/Plugins/…"`.

## In reports about a change

By itself the page shows every changed value of assets, prefabs and scenes with the names of the objects, new and deleted objects, changed pictures, and what the editor does not warn about: values lost because a field was renamed without `FormerlySerializedAs`, references to deleted files, new files without `.meta`.

For new content look whether anything hands it out yet, and whether it has what its neighbours have.
