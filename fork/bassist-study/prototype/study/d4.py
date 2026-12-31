import sys,os
sys.path.insert(0,os.environ['SUBOCT_TOOLS']+'/study_scripts'); sys.path.insert(0,os.environ['SUBOCT_TOOLS'])
import diag3; diag3.main(sys.argv[1],('v6_di','v6f_di'))
