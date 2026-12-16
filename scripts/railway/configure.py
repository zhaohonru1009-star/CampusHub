#!/usr/bin/env python3
"""Reapply the checked-in settings to the existing Railway application services."""
import subprocess
import sys

from control import CONFIG, ROOT, api, inventory


def main():
    identity, services = inventory()
    mutation = '''mutation ($service: String!, $environment: String!, $input: ServiceInstanceUpdateInput!) {
        serviceInstanceUpdate(serviceId: $service, environmentId: $environment, input: $input)
    }'''
    for name, settings in CONFIG['services'].items():
        response = api(mutation, service=services[name]['serviceId'], environment=identity['environment'],
                       input=settings['deployment'])
        if not response['serviceInstanceUpdate']:
            raise RuntimeError(f'{name} 的服务配置未应用。')
        command = ['railway', 'variable', 'set', '--project', identity['project'], '--service', name,
                   '--environment', identity['environment'], '--skip-deploys']
        values = [f'{key}={value}' for key, value in settings['variables'].items()]
        result = subprocess.run([*command, *values], cwd=ROOT, capture_output=True, timeout=45)
        if result.returncode:
            raise RuntimeError(f'{name} 的公共配置变量未应用。')
        print(f'{name} 部署配置已保存。')


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1)
