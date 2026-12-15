$p=App\Models\Project::firstOrCreate(['team_id'=>0,'name'=>'访问统计与运维中心']);
$e=$p->environments()->where('name','production')->firstOrFail();
$s=App\Models\Service::firstOrNew(['name'=>'studio-umami','environment_id'=>$e->id]);
if($s->exists){echo "Already created";return;}
$d=App\Models\StandaloneDocker::findOrFail(0);
$s->server_id=0;
$s->destination_id=$d->id;
$s->destination_type=$d->getMorphClass();
$s->connect_to_docker_network=false;
$s->docker_compose_raw=str_replace(['DBPASS','APPKEY','TWOFAKEY'],[bin2hex(random_bytes(24)),bin2hex(random_bytes(32)),bin2hex(random_bytes(32))],base64_decode('COMPOSE64'));
DB::transaction(function() use ($s){$s->save();$s->parse(isNew:true);$s->ensureDockerComposeAccepted();});
echo $p->uuid." ".$e->uuid." ".$s->uuid.PHP_EOL;
App\Actions\Service\StartService::dispatch($s);