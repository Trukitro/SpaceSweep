import unittest
from unittest.mock import patch
from spacesweep import transfermon as m

def row(**kw):
    r=dict(name='6 H:',device='USB1',stamp=100,freq=100,rb=0,wb=0,rc=0,wc=0,
           rt=0,wt=0,rbase=0,wbase=0,queue=0)
    r.update(kw);return r

class TransferTests(unittest.TestCase):
    def test_rates_use_elapsed_time_not_assumed_poll_interval(self):
        r=m.delta(row(),row(stamp=500,rb=8000000,rc=100,rt=200,rbase=100))
        self.assertEqual(r['read_mbs'],2)
        self.assertEqual(r['iops'],25)
        self.assertEqual(r['read_ms'],20)

    def test_idle_latency_is_unknown_not_zero(self):
        r=m.delta(row(),row(stamp=500))
        self.assertIsNone(r['read_ms'])
        self.assertEqual(m.assess(r,50),'idle')

    def test_device_change_and_counter_reset_are_gaps(self):
        self.assertIsNone(m.delta(row(),row(stamp=500,device='USB2')))
        self.assertIsNone(m.delta(row(rb=200),row(stamp=500,rb=100)))
        self.assertIsNone(m.delta(row(),row(stamp=10000)))

    def test_timer_wrap_is_not_negative_latency(self):
        r=m.delta(row(rt=4000000000),row(stamp=500,rt=2,rbase=1,rc=1))
        self.assertIsNone(r['read_ms'])

    def test_small_io_is_not_hardware_failure(self):
        r=m.delta(row(),row(stamp=500,wb=100000,wc=100,wbase=100,wt=1))
        self.assertEqual(m.assess(r),'small_io')

    def test_pending_without_progress_distinct_from_idle(self):
        r=m.delta(row(),row(stamp=500,queue=2))
        self.assertEqual(m.assess(r),'waiting')

    def test_rare_slow_read_does_not_condemn_write_stream(self):
        r=dict(read_mbs=.01,write_mbs=3,iops=600,read_iops=.5,write_iops=599.5,
               read_ms=80,write_ms=.2,queue=0,io_kib=5)
        self.assertEqual(m.assess(r),'small_io')

    def test_no_perf_data_not_valid_empty_sample(self):
        with patch.object(m.usbdisks,'_ps',return_value=None):
            self.assertFalse(m.collect()['complete'])

    def test_validates_drive_letters_before_start(self):
        with self.assertRaises(ValueError):m.start('C;evil','H')
