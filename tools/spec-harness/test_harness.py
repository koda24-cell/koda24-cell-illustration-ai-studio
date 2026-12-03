import copy
import unittest
from harness import validate, scoped, verify

SPEC = dict(version=1, id='TEST-1', domain='harness', goal='goal', rationale='why', non_goals='none', risk='low', rollback='revert', scope=['harness/*'], requirements=[dict(id='TEST-1-001', acceptance='works', check='harness-tests', test_ref='test_harness.py')])

class GateTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate(SPEC), SPEC)
    def test_missing_requirement(self):
        with self.assertRaises(ValueError):
            validate(dict(SPEC, requirements=[]))
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            validate(dict(SPEC, requirements=SPEC['requirements'] * 2))
    def test_unregistered_check(self):
        s = copy.deepcopy(SPEC)
        s['requirements'][0]['check'] = 'arbitrary-shell'
        with self.assertRaises(ValueError):
            validate(s)
    def test_scope(self):
        self.assertEqual(scoped(SPEC, ['harness/a.py', 'script.js', 'spec.json'], 'spec.json'), ['script.js'])
    def test_wildcard(self):
        for pattern in ('**', '***', '?*', '[ab]*', './*'):
            with self.assertRaises(ValueError):
                validate(dict(SPEC, scope=[pattern]))
    def test_evidence(self):
        evidence = dict(head='abc', spec_sha256='def', results=[dict(id='TEST-1-001', status='passed', source='run URL')])
        verify(SPEC, evidence, 'abc', 'def')
        with self.assertRaises(ValueError):
            verify(SPEC, evidence, 'new', 'def')
        with self.assertRaises(ValueError):
            verify(SPEC, dict(evidence, results=[]), 'abc', 'def')
        with self.assertRaises(ValueError):
            verify(SPEC, dict(evidence, results=[dict(id='TEST-1-001', status='not_checked', source='run URL')]), 'abc', 'def')
        with self.assertRaises(ValueError):
            verify(SPEC, dict(evidence, results=evidence['results'] * 2), 'abc', 'def')

if __name__ == '__main__':
    unittest.main()
