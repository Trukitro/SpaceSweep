import copy
import json
import time
import unittest
from unittest.mock import patch
from spacesweep import dockdiag, dockbench, usbdisks
from spacesweep.jobs import Job
from .test_core import TempCase


def topology():
    return {'complete': True, 'docks': [{'id': 'usb1', 'disks': [
        {'number': 7, 'size': 500000000000, 'instance': 'usb-disk',
         'volumes': [{'letter': 'I', 'volume_id': 'volume-guid'}], 'smart': {'status': 'no_media_warning'},
         'identity': 'ata:REAL'}]}]}


class DockTests(TempCase):
    def tearDown(self):
        dockdiag._latest = None
        super().tearDown()

    def test_usb3_v2_overrides_legacy_highspeed(self):
        raw = bytearray(16); raw[12:16] = (3).to_bytes(4,'little')
        self.assertEqual(usbdisks.apply_v2({'speed':'high'},raw)['speed'],'super')
        raw[12:16] = (2).to_bytes(4,'little')
        self.assertEqual(usbdisks.apply_v2({'speed':'high'},raw)['speed'],'high')
        self.assertIsNone(usbdisks.apply_v2({'speed':None},raw)['speed'])

    def test_smart_missing_is_not_healthy(self):
        self.assertEqual(dockdiag.parse_smart({})['status'],'unknown')
        self.assertEqual(dockdiag.parse_smart({'smart_status':{'passed':False}})['status'],'bad')

    def test_pending_sector_overrides_pass(self):
        data={'serial_number':'ABC','smart_status':{'passed':True},'ata_smart_attributes':{'table':[
            {'id':5,'raw':{'value':0}},{'id':197,'raw':{'value':1}},{'id':198,'raw':{'value':0}}]}}
        r=dockdiag.parse_smart(data)
        self.assertEqual(r['status'],'bad');self.assertEqual(r['identity'],'ata:ABC')

    def test_concurrent_total_uses_wall_window_not_sum_of_rates(self):
        results=[{'phases':{'read':{'start':10,'end':12,'bytes':200000000}}},
                 {'phases':{'read':{'start':11,'end':15,'bytes':200000000}}}]
        self.assertEqual(dockdiag.aggregate(results,True)['read'],80)
        self.assertIsNone(dockdiag.aggregate(results,False)['read'])

    def test_volume_change_refuses_before_open(self):
        with patch.object(dockbench,'volume_id',return_value='other'):
            with self.assertRaises(ValueError):
                dockbench.run({'root':'I:\\','volume_id':'old'},16,True)

    def test_reconnected_during_smart_discards_identity(self):
        first=topology();changed=copy.deepcopy(first);changed['docks'][0]['disks'][0]['number']=8
        with patch.object(dockdiag,'isolated',side_effect=[first,{'events':[],'complete':True},
              {'identity':'ata:ABC','status':'no_media_warning'},changed]):
            result=dockdiag.scan(Job('test'))
        self.assertFalse(result['complete'])
        self.assertIsNone(result['docks'][0]['disks'][0]['identity'])

    def test_old_events_not_attached_to_current_disks(self):
        event={'record':5,'id':153,'msg':'Disk 7 was retried','time':'2026-12-05T11:00:00'}
        with patch.object(dockdiag,'isolated',side_effect=[topology(),{'events':[event],'complete':True}]):
            result=dockdiag.scan(Job('test'),False)
        self.assertNotIn('events',result['docks'][0]['disks'][0])
        self.assertEqual(result['events'],[event])

    def test_write_blocked_on_recent_disk_errors(self):
        baseline=topology();baseline.update(time=time.time(),smart_collected=True)
        dockdiag._latest=baseline
        with patch.object(dockdiag,'isolated',side_effect=[topology(),{'complete':True,'events':[{'msg':'Disk 7 was retried','record':5}]}]) as run:
            with self.assertRaisesRegex(ValueError,'Escritura bloqueada'):
                dockdiag.benchmark(Job('test'),'usb1',['I:\\'],64,False,True)
            self.assertEqual(run.call_count,2)

    def test_unknown_events_not_zero_for_write(self):
        baseline=topology();baseline.update(time=time.time(),smart_collected=True);dockdiag._latest=baseline
        with patch.object(dockdiag,'isolated',side_effect=[topology(),{'complete':False}]):
            with self.assertRaisesRegex(ValueError,'Escritura bloqueada'):
                dockdiag.benchmark(Job('test'),'usb1',['I:\\'],64,False,True)

    def test_refuse_changed_topology(self):
        baseline=topology();baseline.update(time=time.time());dockdiag._latest=baseline
        changed=topology();changed['docks'][0]['disks'][0]['volumes'][0]['volume_id']='other'
        with patch.object(dockdiag,'isolated',return_value=changed):
            with self.assertRaisesRegex(ValueError,'Cambió'):
                dockdiag.benchmark(Job('test'),'usb1',['I:\\'])

    def test_model_is_not_inferred_from_chip(self):
        r=dockdiag.save_model('usb1','ds-u3b4')
        self.assertEqual(r['model'],'DS-U3B4')
        self.assertIn('no se ha certificado',r['status'])
        with self.assertRaises(ValueError):dockdiag.save_model('usb1','../firmware.exe')

    def test_busy_operations_rejected(self):
        dockdiag._lock.acquire()
        try:
            with self.assertRaisesRegex(ValueError,'marcha'):dockdiag.scan(Job('test'))
        finally:dockdiag._lock.release()


if __name__=='__main__':unittest.main()
