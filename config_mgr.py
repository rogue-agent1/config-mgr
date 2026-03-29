#!/usr/bin/env python3
"""Config manager: layered sources, env vars, validation, hot reload."""
import sys, os, json, re

class ConfigSchema:
    def __init__(self, fields=None): self.fields = fields or {}
    def add(self, name, dtype, default=None, required=False, validator=None):
        self.fields[name] = {"type":dtype,"default":default,"required":required,"validator":validator}
    def validate(self, config):
        errors = []
        for name, spec in self.fields.items():
            if name not in config:
                if spec["required"]: errors.append(f"Missing required: {name}")
                continue
            val = config[name]
            if spec["type"] == "int" and not isinstance(val, int): errors.append(f"{name}: expected int")
            elif spec["type"] == "str" and not isinstance(val, str): errors.append(f"{name}: expected str")
            elif spec["type"] == "bool" and not isinstance(val, bool): errors.append(f"{name}: expected bool")
            if spec.get("validator") and not spec["validator"](val):
                errors.append(f"{name}: validation failed")
        return errors

class ConfigManager:
    def __init__(self, schema=None):
        self.layers = []; self.merged = {}; self.schema = schema
        self.watchers = []
    def add_layer(self, name, data, priority=0):
        self.layers.append({"name":name,"data":data,"priority":priority})
        self.layers.sort(key=lambda l: l["priority"])
        self._merge()
    def add_env_layer(self, prefix="APP_", priority=5):
        data = {}
        for key, val in os.environ.items():
            if key.startswith(prefix):
                config_key = key[len(prefix):].lower()
                try: val = json.loads(val)
                except: pass
                data[config_key] = val
        self.add_layer("env", data, priority)
    def _merge(self):
        old = dict(self.merged); self.merged = {}
        if self.schema:
            for name, spec in self.schema.fields.items():
                if spec["default"] is not None: self.merged[name] = spec["default"]
        for layer in self.layers: self.merged.update(layer["data"])
        if old != self.merged:
            for watcher in self.watchers: watcher(old, self.merged)
    def get(self, key, default=None): return self.merged.get(key, default)
    def validate(self):
        if self.schema: return self.schema.validate(self.merged)
        return []
    def on_change(self, fn): self.watchers.append(fn)

def main():
    schema = ConfigSchema()
    schema.add("host", "str", "localhost", required=True)
    schema.add("port", "int", 8080, required=True, validator=lambda v: 1<=v<=65535)
    schema.add("debug", "bool", False)
    schema.add("workers", "int", 4)
    cfg = ConfigManager(schema)
    cfg.add_layer("defaults", {"host":"localhost","port":8080,"debug":False}, 0)
    cfg.add_layer("file", {"port":9090,"workers":8}, 1)
    cfg.add_layer("cli", {"debug":True}, 10)
    print(f"  host={cfg.get('host')}, port={cfg.get('port')}, debug={cfg.get('debug')}, workers={cfg.get('workers')}")
    errors = cfg.validate(); print(f"  Validation: {'OK' if not errors else errors}")
    print(f"  Layers: {[l['name'] for l in cfg.layers]}")

if __name__ == "__main__": main()
