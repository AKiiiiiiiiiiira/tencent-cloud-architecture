$p=App\Models\Project::firstOrCreate(['team_id'=>0,'name'=>'部门 Studio 日历']);
$e=$p->environments()->where('name','production')->firstOrFail();
$s=App\Models\Service::firstOrNew(['name'=>'studio-calendar','environment_id'=>$e->id]);
$d=App\Models\StandaloneDocker::findOrFail(0);
$new=!$s->exists;
$s->server_id=0;
$s->destination_id=$d->id;
$s->destination_type=$d->getMorphClass();
$s->connect_to_docker_network=false;
$s->docker_compose_raw=base64_decode('COMPOSE64');
DB::transaction(function() use ($s,$new){$s->save();$s->parse(isNew:$new);$s->ensureDockerComposeAccepted();});
echo $p->uuid." ".$e->uuid." ".$s->uuid.PHP_EOL;
App\Actions\Service\StartService::dispatch($s);

